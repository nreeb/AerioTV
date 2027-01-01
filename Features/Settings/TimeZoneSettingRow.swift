import SwiftUI

/// Settings > Appearance > Time Zone. Each choice shows the time it is there
/// now, so the right one is the one that matches the clock on the wall.
struct TimeZoneSettingRow: View {
    @AppStorage(AppTimeZone.defaultsKey) private var choice = AppTimeZone.automatic
    /// The times follow the Time Format setting.
    @AppStorage(ClockFormat.defaultsKey) private var timeFormat = "system"
    @State private var now = Date()
    private let tick = Timer.publish(every: 15, on: .main, in: .common).autoconnect()

    #if os(tvOS)
    private static let footnote = "Pick the one that shows the right time now."
    #else
    private static let footnote = "If program times are off, pick the city or UTC offset that shows the right time now. Applies to this device only."
    #endif

    private var options: [SettingsChoice<String>] {
        let f = DateFormatter()
        f.dateFormat = ClockFormat.short().dateFormat
        let byHand = (AppTimeZone.cities + AppTimeZone.fixed).map { id in
            f.timeZone = AppTimeZone.zone(for: id, device: .current, now: now)
            return SettingsChoice(id, AppTimeZone.label(id), subtitle: f.string(from: now), icon: "globe")
        }
        return [SettingsChoice(AppTimeZone.automatic, AppTimeZone.label(AppTimeZone.automatic),
                               subtitle: "Your device's time zone", icon: "globe")] + byHand
    }

    var body: some View {
        SettingsChoicePicker("Time Zone",
                             options: options,
                             selection: $choice,
                             footer: Self.footnote,
                             icon: "globe",
                             unmatchedTitle: AppTimeZone.label(AppTimeZone.automatic))
            .onReceive(tick) { date in
                // Only when the shown minute changes.
                if Int(date.timeIntervalSince1970 / 60) != Int(now.timeIntervalSince1970 / 60) { now = date }
            }
    }
}
