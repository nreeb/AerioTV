import Foundation

/// Settings > Appearance > Time Zone: the zone every clock and day label in
/// the app uses. Automatic follows the device.
///
/// A device knows a zone's rules only as well as its last system update. When
/// a place changes its clocks, a device that gets no more updates shows every
/// program an hour off there, and picking the same city by name would use the
/// same old rules. `moved` carries what such a device is missing. Mirrors the
/// Android core/ui/TimeZoneRules.kt.
///
/// For display only. A reminder's notification and the background refresh
/// time are given to the system as clock times, which it reads in the
/// device's own zone: keep those on `Calendar.current`.
enum AppTimeZone {
    /// Per device and not synced: another device can have right rules, or be
    /// somewhere else.
    static let defaultsKey = "appTimeZone"
    static let automatic = "system"

    private struct Moved {
        let offsetHours: Int
        let since: Date
    }

    /// Places that stopped changing their clocks and keep one offset from UTC
    /// all year, from the IANA time zone data: the difference between release
    /// 2024a and 2026f for 2025 to 2028. Each offset was already in use there
    /// since March 2026, as summer time, so it is right for the guide's past
    /// days too. Only the time of a recording from an earlier winter reads an
    /// hour late on a device with old rules.
    private static let moved: [String: Moved] = {
        let central = Moved(offsetHours: -5, since: Date(timeIntervalSince1970: 1_793_516_400)) // 2026-11-01 07:00 UTC
        let mountain = Moved(offsetHours: -6, since: Date(timeIntervalSince1970: 1_793_520_000)) // 2026-11-01 08:00 UTC
        let pacific = Moved(offsetHours: -7, since: Date(timeIntervalSince1970: 1_793_523_600)) // 2026-11-01 09:00 UTC
        return [
            "America/Winnipeg": central, "America/Rainy_River": central, "Canada/Central": central,
            "America/Edmonton": mountain, "America/Yellowknife": mountain,
            "America/Inuvik": mountain, "Canada/Mountain": mountain,
            "America/Vancouver": pacific, "Canada/Pacific": pacific,
        ]
    }()

    /// The cities offered by hand. Same list and order as Android.
    static let cities = [
        "Pacific/Honolulu", "America/Anchorage", "America/Los_Angeles", "America/Vancouver",
        "America/Phoenix", "America/Denver", "America/Edmonton", "America/Regina", "America/Mexico_City",
        "America/Chicago", "America/Winnipeg", "America/Bogota", "America/Panama", "America/New_York",
        "America/Toronto", "America/Halifax", "America/Puerto_Rico", "America/St_Johns",
        "America/Sao_Paulo", "America/Argentina/Buenos_Aires", "Europe/London", "Europe/Dublin",
        "Europe/Lisbon", "Europe/Madrid", "Europe/Paris", "Europe/Berlin", "Europe/Rome",
        "Europe/Amsterdam", "Europe/Stockholm", "Europe/Warsaw", "Africa/Lagos", "Africa/Cairo",
        "Africa/Johannesburg", "Europe/Athens", "Europe/Bucharest", "Europe/Istanbul", "Europe/Moscow",
        "Asia/Dubai", "Asia/Karachi", "Asia/Kolkata", "Asia/Dhaka", "Asia/Bangkok", "Asia/Singapore",
        "Asia/Hong_Kong", "Asia/Manila", "Australia/Perth", "Asia/Tokyo", "Asia/Seoul",
        "Australia/Adelaide", "Australia/Brisbane", "Australia/Sydney", "Pacific/Auckland",
    ]

    /// "UTC-11" to "UTC+14", for a place whose rules neither the device nor
    /// the app knows.
    static let fixed = (-11...14).map { $0 == 0 ? "UTC" : $0 > 0 ? "UTC+\($0)" : "UTC\($0)" }

    /// "Winnipeg", "St. John's", "UTC-5".
    static func label(_ choice: String) -> String {
        switch choice {
        case automatic: return "Automatic"
        case "America/St_Johns": return "St. John's"
        case "America/Sao_Paulo": return "S\u{e3}o Paulo"
        default:
            return (choice.split(separator: "/").last.map(String.init) ?? choice)
                .replacingOccurrences(of: "_", with: " ")
        }
    }

    /// The zone for a choice. `device` is the device's own zone; `lookup`
    /// gives the device's rules for a name. A choice nobody knows is Automatic.
    static func zone(for choice: String, device: TimeZone, now: Date,
                     lookup: (String) -> TimeZone? = { TimeZone(identifier: $0) }) -> TimeZone {
        if fixed.contains(choice) { return fixedZone(Int(choice.dropFirst(3)) ?? 0) }
        if cities.contains(choice), let city = lookup(choice) {
            return corrected(city, name: choice, now: now)
        }
        return corrected(device, name: device.identifier, now: now)
    }

    /// `zone` itself, unless the device's rules for it are out of date.
    private static func corrected(_ zone: TimeZone, name: String, now: Date) -> TimeZone {
        guard let moved = moved[name], now >= moved.since else { return zone }
        // Both halves of the year: in summer old rules give the right offset
        // today and the wrong one for a program after the clocks change.
        let right = moved.offsetHours * 3600
        let upToDate = (0...12).allSatisfy {
            zone.secondsFromGMT(for: moved.since.addingTimeInterval(Double($0) * 30 * 86_400)) == right
        }
        return upToDate ? zone : fixedZone(moved.offsetHours)
    }

    private static func fixedZone(_ hours: Int) -> TimeZone {
        TimeZone(secondsFromGMT: hours * 3600) ?? .gmt
    }

    // MARK: - In effect

    // Guarded by `lock`. Guide cells ask on every draw, so the answer is kept
    // until the choice or the device's zone changes, or a minute has passed
    // (a box can start with a wrong clock and set it later).
    nonisolated(unsafe) private static var held: (choice: String, device: String, minute: Int, zone: TimeZone)?
    private static let lock = NSLock()

    static var choice: String { UserDefaults.standard.string(forKey: defaultsKey) ?? automatic }

    /// The zone to show times in.
    static var current: TimeZone {
        let choice = choice
        let device = TimeZone.current
        let now = Date()
        let minute = Int(now.timeIntervalSince1970 / 60)
        lock.lock(); defer { lock.unlock() }
        if let held, held.choice == choice, held.device == device.identifier, held.minute == minute {
            return held.zone
        }
        let zone = zone(for: choice, device: device, now: now)
        held = (choice, device.identifier, minute, zone)
        return zone
    }

    /// The person's calendar in that zone, for "Today", day starts and hours
    /// people see.
    static var calendar: Calendar {
        var c = Calendar.current
        c.timeZone = current
        return c
    }

    /// A new formatter in that zone. Do not keep it in a `static let`: it
    /// would stay in the zone it was made in.
    static func formatter(template: String? = nil) -> DateFormatter {
        let f = DateFormatter()
        f.timeZone = current
        if let template { f.setLocalizedDateFormatFromTemplate(template) }
        return f
    }
}
