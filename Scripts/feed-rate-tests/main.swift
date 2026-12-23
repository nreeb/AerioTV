import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}
func near(_ a: Double?, _ b: Double, _ tol: Double = 0.02) -> Bool {
    guard let a else { return false }
    return abs(a - b) <= tol
}

/// One sample a second; media jumps +10 s every 10 s (real time on average).
func bursty(_ untilSec: Int) -> [(wall: TimeInterval, media: Double)] {
    (0...untilSec).map { t in (wall: Double(t), media: Double((t / 10) * 10)) }
}

// A bursty feed keeps up over the long window even with a trailing gap.
check(near(FeedRatePolicy.longRatio(bursty(109)), 1.0), "bursty long ratio")

// The 30 s window misreads the same feed.
let tail = bursty(109).filter { $0.wall >= 81 }
let short = (tail.last!.media - tail.first!.media) / (tail.last!.wall - tail.first!.wall)
check(short < 0.9, "short ratio reads low (\(short))")

// A starved feed stays low in the long window.
check(near(FeedRatePolicy.longRatio((0...100).map { (wall: Double($0), media: Double($0) * 0.7) }), 0.7),
      "starved long ratio")

// The long ratio needs a span and an advance.
check(FeedRatePolicy.longRatio([]) == nil, "empty")
check(FeedRatePolicy.longRatio(bursty(30)) == nil, "short span")
check(FeedRatePolicy.longRatio((0...60).map { (wall: Double($0), media: 5.0) }) == nil, "no advance")

// Either window saying the feed keeps up counts.
check(FeedRatePolicy.effectiveRatio(short: 0.7, long: 1.0, silence: 9) == 1.0, "max of both")
check(FeedRatePolicy.effectiveRatio(short: 0.7, long: 0.68, silence: 9) == 0.7, "both low")
check(FeedRatePolicy.effectiveRatio(short: 0.76, long: nil, silence: 9) == 0.76, "long filling")
check(FeedRatePolicy.effectiveRatio(short: nil, long: 0.95, silence: 9) == 0.95, "short filling")
check(FeedRatePolicy.effectiveRatio(short: nil, long: nil, silence: 0) == nil, "none")

// A feed that went quiet for good is not mistaken for a bursty one.
check(FeedRatePolicy.effectiveRatio(short: 0.0, long: 1.02, silence: 88) == 0.0, "gone quiet")
check(FeedRatePolicy.effectiveRatio(short: 0.1, long: 1.02, silence: 16) == 0.1, "past the cap")
check(FeedRatePolicy.effectiveRatio(short: 0.7, long: 1.02, silence: 10) == 1.02, "burst gap")
check(FeedRatePolicy.effectiveRatio(short: 0.7, long: 1.02, silence: FeedRatePolicy.maxSilenceForLong) == 1.02,
      "at the cap")

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
