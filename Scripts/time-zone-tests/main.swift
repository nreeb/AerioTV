import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}
func at(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }
func offset(_ z: TimeZone, _ d: Date) -> Int { z.secondsFromGMT(for: d) / 3600 }

let newYear = at("2027-01-01T18:00:00Z")
let july = at("2027-07-01T18:00:00Z")
let chicago = TimeZone(identifier: "America/Chicago")!
/// A device with old rules: Winnipeg still changes its clocks like Chicago.
func oldRules(_ id: String) -> TimeZone? {
    switch id {
    case "America/Winnipeg": return TimeZone(identifier: "America/Chicago")
    case "America/Edmonton": return TimeZone(identifier: "America/Denver")
    case "America/Vancouver": return TimeZone(identifier: "America/Los_Angeles")
    default: return TimeZone(identifier: id)
    }
}
@MainActor func pick(_ choice: String, device: TimeZone = chicago, now: Date = newYear) -> TimeZone {
    AppTimeZone.zone(for: choice, device: device, now: now, lookup: oldRules)
}

// MARK: - Which zone

do {
    check(pick("America/Winnipeg").secondsFromGMT(for: newYear) == -5 * 3600, "Winnipeg in winter, old rules")
    check(pick("America/Winnipeg", now: july).secondsFromGMT(for: newYear) == -5 * 3600,
          "asked in summer, a winter program is right too")
    check(offset(pick("America/Edmonton"), newYear) == -6, "Edmonton")
    check(offset(pick("America/Vancouver"), newYear) == -7, "Vancouver")
    check(offset(pick("America/Chicago"), newYear) == -6, "Chicago still changes its clocks")
    check(offset(pick("America/Chicago"), july) == -5, "Chicago in summer")
    check(pick("America/Winnipeg", now: at("2026-10-31T12:00:00Z")) == chicago, "nothing changes before the date")

    check(pick(AppTimeZone.automatic) == chicago, "Automatic follows the device")
    check(pick("Nowhere/Else") == chicago, "an unknown choice is Automatic")
    // The device's own Winnipeg, whichever rules this machine has.
    let device = TimeZone(identifier: "America/Winnipeg")!
    check(offset(pick(AppTimeZone.automatic, device: device), newYear) == -5, "Automatic on a device in Winnipeg")

    check(offset(pick("UTC-5"), newYear) == -5, "UTC-5")
    check(offset(pick("UTC+14"), newYear) == 14, "UTC+14")
    check(offset(pick("UTC"), newYear) == 0, "UTC")
}

// MARK: - The list

do {
    check(AppTimeZone.cities.count == 52 && AppTimeZone.fixed.count == 26, "same number of choices as Android")
    check(Set(AppTimeZone.cities + AppTimeZone.fixed).count == 78, "no choice twice")
    for id in AppTimeZone.cities { check(TimeZone(identifier: id) != nil, "the system knows \(id)") }
    check(AppTimeZone.label("America/Winnipeg") == "Winnipeg", "label")
    check(AppTimeZone.label("America/Argentina/Buenos_Aires") == "Buenos Aires", "label with a space")
    check(AppTimeZone.label("America/St_Johns") == "St. John's", "label of St. John's")
    check(AppTimeZone.label("UTC-5") == "UTC-5", "label of an offset")
}

// MARK: - In effect: a change reaches the clock, the calendar and event names

do {
    let defaults = UserDefaults.standard
    defer { defaults.removeObject(forKey: AppTimeZone.defaultsKey); defaults.removeObject(forKey: ClockFormat.defaultsKey) }
    defaults.set("24", forKey: ClockFormat.defaultsKey)
    let game = at("2027-01-02T01:00:00Z")
    let name = "A vs B @ Jan 02 2027 8:00 PM"

    defaults.set("UTC-6", forKey: AppTimeZone.defaultsKey)
    let early = ClockFormat.guideShort()
    check(ClockFormat.short().string(from: game) == "19:00", "the clock in UTC-6")
    check(EventTimeParser.cachedStart(for: name, now: newYear) == at("2027-01-03T02:00:00Z"), "an event name in UTC-6")
    let label = EventTimeParser.startLabel(for: name, now: newYear)

    defaults.set("UTC-5", forKey: AppTimeZone.defaultsKey)
    check(ClockFormat.short().string(from: game) == "20:00", "the clock follows the change")
    check(ClockFormat.guideShort() !== early, "guide cells compare the formatter, so it must be another one")
    check(AppTimeZone.calendar.component(.hour, from: game) == 20, "the calendar follows the change")
    check(AppTimeZone.calendar.component(.day, from: at("2027-01-02T04:30:00Z")) == 1, "the day too")
    check(EventTimeParser.cachedStart(for: name, now: newYear) == at("2027-01-03T01:00:00Z"), "a kept event time is read again")
    check(EventTimeParser.startLabel(for: name, now: newYear) == label, "and still reads 8:00 PM, as in the name")
    check(EventTimeParser.cachedStart(for: "A vs B @ Jan 02 2027 8:00 PM ET", now: newYear) == at("2027-01-03T01:00:00Z"),
          "a zone in the name wins")
}

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
