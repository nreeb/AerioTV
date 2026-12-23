import Foundation

// Top-level variables in main.swift belong to the main actor, so whatever
// touches them has to as well.
var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}

typealias Hold = Live503WalkHold
let reason = "ingest failed: HTTP 503 | reason=No available streams for this channel"
let words = "No available streams for this channel"
let held503 = Hold.Held(reason: reason, serverReason: words)

/// A hold with one 503 in it.
@MainActor func holding() -> Hold {
    var h = Hold()
    h.hold(reason: reason, serverReason: words)
    return h
}

// No 503 was held: every step end is nothing, whatever the outcome.
for outcome in [Hold.StepOutcome.switched, .noSwitch, .standingRetry, .ended] {
    var h = Hold()
    check(h.stepEnded(outcome, restartedPipeline: false, sessionCurrent: true, tileBlocked: false) == .nothing,
          "nothing held, \(outcome)")
}

// The silent-start step switched streams behind a connection the 503 had
// already ended: the same URL is opened again.
var a = holding()
check(a.stepEnded(.switched, restartedPipeline: false, sessionCurrent: true, tileBlocked: false) == .reopenSameURL,
      "switched on a dead ingest reopens")
check(a.held == nil, "the 503 is released once")
check(a.stepEnded(.switched, restartedPipeline: false, sessionCurrent: true, tileBlocked: false) == .nothing,
      "a second end finds nothing")

// A 503 step restarts the pipeline itself after a switch.
var b = holding()
check(b.stepEnded(.switched, restartedPipeline: true, sessionCurrent: true, tileBlocked: false) == .nothing,
      "the 503 step restarts by itself")
check(b.held == nil, "released after the 503 step")

// No switch was possible and nothing is scheduled: the 503 recovery runs
// now, with the server's own words.
var c = holding()
check(c.stepEnded(.noSwitch, restartedPipeline: false, sessionCurrent: true, tileBlocked: false)
        == .run503Recovery(held503), "no switch runs the held 503")
check(c.held == nil, "released after no switch")

// The standing retry already stopped the pipeline and will open it again.
var d = holding()
check(d.stepEnded(.standingRetry, restartedPipeline: false, sessionCurrent: true, tileBlocked: false) == .nothing,
      "standing retry owns it")

// Bytes arrived, or the tile was stopped by another recovery.
var e = holding()
check(e.stepEnded(.ended, restartedPipeline: false, sessionCurrent: true, tileBlocked: false) == .nothing,
      "ended early: someone else acts")
check(e.held == nil, "released after an early end")

// An error card or a stop notice owns the tile: nothing starts under it.
for outcome in [Hold.StepOutcome.switched, .noSwitch] {
    var h = holding()
    check(h.stepEnded(outcome, restartedPipeline: false, sessionCurrent: true, tileBlocked: true) == .nothing,
          "blocked tile, \(outcome)")
    check(h.held == nil, "blocked tile releases, \(outcome)")
}

// A step that outlived its tune touches nothing: the held 503 belongs to
// the tune showing now and its own step will release it.
for outcome in [Hold.StepOutcome.switched, .noSwitch, .standingRetry, .ended] {
    var h = holding()
    check(h.stepEnded(outcome, restartedPipeline: false, sessionCurrent: false, tileBlocked: false) == .nothing,
          "stale step, \(outcome)")
    check(h.held == held503, "stale step keeps the hold, \(outcome)")
}

// The latest 503 wins.
var f = Hold()
f.hold(reason: "ingest failed: HTTP 503 | reason=Channel resources unavailable", serverReason: "Channel resources unavailable")
f.hold(reason: reason, serverReason: words)
check(f.stepEnded(.noSwitch, restartedPipeline: false, sessionCurrent: true, tileBlocked: false)
        == .run503Recovery(held503), "latest 503 wins")

// A new tune, Retry, a stop notice or teardown forgets it.
var g = holding()
g.reset()
check(g.held == nil, "reset forgets")
check(g.stepEnded(.noSwitch, restartedPipeline: false, sessionCurrent: true, tileBlocked: false) == .nothing,
      "nothing after reset")

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
