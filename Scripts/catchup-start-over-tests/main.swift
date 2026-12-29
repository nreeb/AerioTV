import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ what: String) {
    if ok { print("ok   \(what)") } else { failures += 1; print("FAIL \(what)") }
}

let hour: Int32 = 60 * 60_000
let minute: Int32 = 60_000

check(CatchupStartOver.resumable(savedMs: nil, durationMs: hour) == nil, "nothing saved")
check(CatchupStartOver.resumable(savedMs: minute, durationMs: hour) == nil, "the first minute is the start")
check(CatchupStartOver.resumable(savedMs: 20 * minute, durationMs: hour) == 20 * minute, "the middle is a place to go on from")
check(CatchupStartOver.resumable(savedMs: 58 * minute, durationMs: hour) == nil, "the last 2 minutes are the end")
check(CatchupStartOver.resumable(savedMs: 20 * minute, durationMs: 0) == 20 * minute, "no known length, no end")

check(CatchupStartOver.offered(resumeMs: 20 * minute), "offered where Watch would go on in the middle")
check(!CatchupStartOver.offered(resumeMs: nil), "not where Watch opens at the start anyway")

check(CatchupStartOver.openingOffsetMs(resumeMs: 20 * minute, fromStart: false) == 20 * minute, "Watch goes on")
check(CatchupStartOver.openingOffsetMs(resumeMs: 20 * minute, fromStart: true) == nil, "Play from Beginning does not")

if failures > 0 { print("\(failures) failure(s)"); exit(1) }
print("ALL TESTS PASSED")
