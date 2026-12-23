import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}
@MainActor func equal(_ got: String, _ want: String, _ name: String) {
    if got != want { failures += 1; print("FAIL: \(name): got \"\(got)\", want \"\(want)\"") }
}

// MARK: - ClockFormat: one time style

do {
    let us = Locale(identifier: "en_US_POSIX")
    let utc = TimeZone(identifier: "UTC")!
    // 2026-12-22 00:00:00 UTC.
    let midnight = Date(timeIntervalSince1970: 1_797_897_600)
    func at(_ hour: Int, _ minute: Int = 0) -> Date {
        midnight.addingTimeInterval(TimeInterval(hour * 3600 + minute * 60))
    }
    func range(_ a: Date, _ b: Date, _ use24: Bool = false) -> String {
        ClockFormat.timeRangeText(start: a, end: b, uses24Hour: use24, locale: us, timeZone: utc)
    }

    equal(ClockFormat.timePattern(uses24Hour: false), "h:mm a", "12-hour time: marker after a space")
    equal(ClockFormat.timePattern(uses24Hour: true), "HH:mm", "24-hour time")
    equal(ClockFormat.hourPattern(uses24Hour: false), "h a", "12-hour hour chip")
    equal(ClockFormat.hourPattern(uses24Hour: true), "HH:mm", "24-hour hour chip")

    equal(range(at(6), at(7)), "6:00 - 7:00 AM", "same half: the marker once")
    equal(range(at(18, 10), at(19, 40)), "6:10 - 7:40 PM", "same half in the evening")
    equal(range(at(11, 30), at(12, 30)), "11:30 AM - 12:30 PM", "across noon: both markers")
    equal(range(at(23, 30), at(24, 30)), "11:30 PM - 12:30 AM", "across midnight: both markers")
    equal(range(at(1), at(25)), "1:00 AM - 1:00 AM", "a day long: both markers")
    equal(range(at(1), at(14)), "1:00 AM - 2:00 PM", "over twelve hours: both markers")
    equal(range(at(7), at(6)), "7:00 AM - 6:00 AM", "end before start: both markers")
    equal(range(at(6), at(6)), "6:00 - 6:00 AM", "no length: the marker once")
    equal(range(at(18), at(19), true), "18:00 - 19:00", "24-hour range")
    equal(range(at(23, 30), at(24, 30), true), "23:30 - 00:30", "24-hour range across midnight")

    // The zone is the one passed in, not the machine's.
    let toronto = TimeZone(identifier: "America/Toronto")!
    equal(ClockFormat.timeRangeText(start: at(16, 30), end: at(17, 30), uses24Hour: false,
                                    locale: us, timeZone: toronto),
          "11:30 AM - 12:30 PM", "the zone passed in decides the half of the day")
}

// MARK: - GuideNowLine: where the now line crosses a cell

do {
    let start = Date(timeIntervalSince1970: 1_797_897_600)
    // 240 points an hour.
    let pps: CGFloat = 240.0 / 3600.0
    func x(_ minutes: Double, width: CGFloat = 240) -> CGFloat? {
        GuideNowLine.x(now: start.addingTimeInterval(minutes * 60), cellStart: start,
                       pointsPerSecond: pps, cellWidth: width)
    }
    check(x(0) == 0, "now at the cell's start: its leading edge")
    check(abs((x(15) ?? -1) - 60) < 0.001, "a quarter of an hour in: 60 points")
    check(x(-1) == nil, "now before the cell: not in it")
    check(x(60) == nil, "now at the cell's end: the next cell's")
    check(x(30, width: 100) == nil, "now past the drawn width (the gap): not in it")
    check(GuideNowLine.x(now: start, cellStart: start, pointsPerSecond: 0, cellWidth: 240) == nil,
          "no scale: no line")
    check(GuideNowLine.width == 2, "a 2 point rule")
}

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
