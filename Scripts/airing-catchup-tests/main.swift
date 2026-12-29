import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ what: String) {
    if ok { print("ok   \(what)") } else { failures += 1; print("FAIL \(what)") }
}

// A one hour program.
let minute = 60_000
let start = Date(timeIntervalSince1970: 1_800_000_000)
let end = start.addingTimeInterval(3600)
func at(_ minutes: Double) -> Date { start.addingTimeInterval(minutes * 60) }

check(!AiringCatchup.offered(hasCatchup: true, start: start, end: end, now: at(-1)), "not offered before it is on")
check(!AiringCatchup.offered(hasCatchup: true, start: start, end: end, now: at(1)), "not when it has just begun")
check(AiringCatchup.offered(hasCatchup: true, start: start, end: end, now: at(20)), "offered in the middle")
check(!AiringCatchup.offered(hasCatchup: false, start: start, end: end, now: at(20)), "not without catch-up")
check(!AiringCatchup.offered(hasCatchup: true, start: start, end: end, now: end), "once over, plain catch-up has it")

check(AiringCatchup.seekLimit(position: 0, start: start, end: end, now: at(20)) == 19 * minute, "a seek stops before the live moment")
check(AiringCatchup.seekLimit(position: 0, start: start, end: end, now: at(0.2)) == 0, "never before the start")
check(AiringCatchup.seekLimit(position: 0, start: start, end: end, now: end) == 60 * minute - 5_000, "a program that is over seeks as before")

let spot = 19 * minute + 10_000
check(AiringCatchup.seekTarget(spot + 30_000, position: spot, start: start, end: end, now: at(20)) == nil, "a skip at the limit goes nowhere")
check(AiringCatchup.seekTarget(30 * minute, position: 10 * minute, start: start, end: end, now: at(20)) == 19 * minute, "as far as there is")
check(AiringCatchup.seekTarget(18 * minute, position: spot, start: start, end: end, now: at(20)) == 18 * minute, "back works")
check(AiringCatchup.seekTarget(spot, position: spot, start: start, end: end, now: at(20)) == spot, "the same place again, as Retry does")
check(AiringCatchup.seekTarget(61 * minute, position: 60 * minute - 1_000, start: start, end: end, now: end) == 60 * minute - 5_000, "over, as before")

var c = AiringCatchup.Continuation()
check(c.next(position: 20 * minute, start: start, end: end, now: at(40)) == .ask, "a part that ended is asked for again")
check(c.next(position: 39 * minute, start: start, end: end, now: at(61)) == .ask, "and the next one, also once it is over")

c = AiringCatchup.Continuation()
check(c.next(position: 20 * minute, start: start, end: end, now: at(21)) == .wait, "nothing new can be there yet")
check(c.next(position: 20 * minute, start: start, end: end, now: at(22)) == .ask, "now it can")

c = AiringCatchup.Continuation()
var asked: [Int] = [], gaveUp: [Int] = [], last = AiringCatchup.Step.wait
for second in 0...600 {
    last = c.next(position: 20 * minute, start: start, end: end, now: at(40).addingTimeInterval(Double(second)))
    if last == .ask { asked.append(second) }
    if last == .giveUp { gaveUp.append(second) }
}
check(asked == [0, 60, 120], "it asks once a minute: \(asked)")
check(gaveUp == [180] && last == .leave, "and gives up once: \(gaveUp)")

c = AiringCatchup.Continuation()
_ = c.next(position: 20 * minute, start: start, end: end, now: at(40))
_ = c.next(position: 20 * minute, start: start, end: end, now: at(41))
check(c.next(position: 35 * minute, start: start, end: end, now: at(41.1)) == .ask, "something new starts the count again")

c = AiringCatchup.Continuation()
check(c.next(position: 58 * minute + 30_000, start: start, end: end, now: end) == .wait, "the last minutes are waited for")
check(c.next(position: 58 * minute + 30_000, start: start, end: end, now: at(61)) == .ask, "and asked for")
check(c.next(position: 59 * minute + 40_000, start: start, end: end, now: at(65)) == .leave, "but not the last seconds")

if failures > 0 { print("\(failures) failure(s)"); exit(1) }
print("ALL TESTS PASSED")
