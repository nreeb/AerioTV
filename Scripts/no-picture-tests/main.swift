import Foundation

// Top-level variables in main.swift belong to the main actor, so whatever
// touches them has to as well.
var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}

// The stall watchdog's own sentence (AVPStallWatchdog in App/TSHLSRemuxer.swift).
let verdict = "ready but no renderable video (audio-only / undecodable video)"

// Two fresh pipelines, then the card, and the card stays.
check(NoPictureLadder.freshPipelines == 2, "two fresh pipelines")
check(NoPictureLadder.next(reason: verdict, attempts: 0) == .freshPipeline, "first verdict: fresh pipeline")
check(NoPictureLadder.next(reason: verdict, attempts: 1) == .freshPipeline, "second verdict: fresh pipeline")
check(NoPictureLadder.next(reason: verdict, attempts: 2) == .card, "third verdict: card")
check(NoPictureLadder.next(reason: verdict, attempts: 3) == .card, "past the budget: still the card")
check(NoPictureLadder.next(reason: verdict, attempts: 50) == .card, "never back to a retry")
check(NoPictureLadder.next(reason: verdict, attempts: -1) == .freshPipeline, "a negative count is none spent")

// Only this reason: every other live failure keeps its own path.
let others = [
    "playback frozen (clock stuck at 12.00s while not paused)",
    "never became ready (~12s at .unknown)",
    "ingest failed: HTTP 503 | reason=No available streams for this channel",
    "ingest failed: HTTP 404",
    "ingest failed: The request timed out.",
    "no video samples",
    "persistent fetch error -12888 x3",
    "item failed (unknown error)",
    "",
]
for reason in others {
    check(!NoPictureLadder.applies(reason), "not this ladder: \(reason)")
    check(NoPictureLadder.next(reason: reason, attempts: 0) == nil, "no step: \(reason)")
    check(NoPictureLadder.next(reason: reason, attempts: 5) == nil, "no card: \(reason)")
}
check(NoPictureLadder.applies(verdict), "the verdict applies")
check(NoPictureLadder.applies("playing but no renderable video (no picture in 8s of play)"), "the black screen verdict applies")

// Sound over a black screen, looked at every 4 s.
@MainActor func verdictAt(_ polls: [(Double, Bool?)]) -> Int? {
    var clock = UnseenPictureClock()
    return polls.firstIndex { clock.poll(at: $0.0, shown: $0.1, pollInterval: 4) }
}
check(verdictAt([(3, false), (7, false), (11, false)]) == 2, "black for 8 s of play")
check(verdictAt([(3, false), (7, false), (7.5, false), (7.5, false)]) == nil, "a wait for data is not play")
check(verdictAt([(3, true), (7, false), (11, false), (15, false)]) == nil, "a picture once is enough")
check(verdictAt([(3, false), (7, true), (11, true)]) == nil, "a late picture is a picture")
check(verdictAt([(3, nil), (7, nil), (11, nil), (15, nil)]) == nil, "a layer that cannot tell is no evidence")
check(verdictAt([(3, false), (7, nil), (11, false), (15, false)]) == nil, "starts over after time off screen")
check(verdictAt([(3, false), (7, false), (60, false), (20, false)]) == nil, "a seek is not play")
check(verdictAt([(.nan, false), (3, false), (7, false), (11, false)]) == 3, "no clock yet")

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
