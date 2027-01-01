import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ what: String) {
    if ok { print("ok   \(what)") } else { failures += 1; print("FAIL \(what)") }
}

check(PlaybackFailure.catchupWindowPlaysOn(reason: "ingest failed: The network connection was lost.", windowReady: true),
      "a download that broke off after the window started plays on")
check(!PlaybackFailure.catchupWindowPlaysOn(reason: "ingest failed: HTTP 404", windowReady: false),
      "a skip to a place without a recording is an error")
check(!PlaybackFailure.catchupWindowPlaysOn(reason: "ingest failed: HTTP 502", windowReady: false),
      "a skip the server failed is an error")
check(!PlaybackFailure.catchupWindowPlaysOn(reason: "unsupported codec: mpeg-2", windowReady: true),
      "another kind of failure is an error")
check(PlaybackFailure.classify(PlaybackFailure.emptyArchive, isCatchup: true) == .archiveUnavailable,
      "an empty archive has the archive's words")

if failures > 0 { print("\(failures) failure(s)"); exit(1) }
print("ALL TESTS PASSED")
