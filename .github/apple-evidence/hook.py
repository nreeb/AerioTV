"""FORK-ONLY, runner copy only."""
import pathlib
p = pathlib.Path('Features/Home/HomeView.swift'); t = p.read_text()
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'; assert t.count(a) == 1, 'onAppear moved'
p.write_text(t.replace(a, a + '            UITestReminders.run()\n') + """
/// Sets a reminder with the app's own call, as the guide's menu does, and writes down every 3 seconds where the reminders are and where the guide has the program.
@MainActor enum UITestReminders {
    static var started = false
    static func note(_ s: String) {
        guard let path = UserDefaults.standard.string(forKey: "uiTestMarks") else { return }
        let line = Data((s + "\\n").utf8)
        if let h = FileHandle(forWritingAtPath: path) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: URL(fileURLWithPath: path)) }
    }
    static func run() {
        guard UserDefaults.standard.string(forKey: "uiTestMarks") != nil, !started else { return }
        started = true
        let base = UserDefaults.standard.double(forKey: "uiTestBase"), refreshAt = UserDefaults.standard.double(forKey: "uiTestRefresh")
        let set = UserDefaults.standard.bool(forKey: "uiTestSet"), t0 = Date()
        @MainActor func minutes(_ d: Date) -> Int { Int((d.timeIntervalSince1970 - base) / 60) }
        Task { @MainActor in
            var done = false, refreshed = false
            while true {
                try? await Task.sleep(for: .seconds(3))
                let shown = ChannelStore.shared.channels.filter { ["Channel 1", "Channel 2", "Channel 3", "Channel 4"].contains($0.name) }
                let guide = shown.flatMap { c in (GuideStore.shared.programs[c.id] ?? []).filter { $0.title == "Match" }.map { "\\(c.name.suffix(1)):\\(minutes($0.start))" } }.sorted()
                if set, !done, guide.count == 4 {
                    done = true
                    for c in shown { for p in GuideStore.shared.programs[c.id] ?? [] where p.title == "Match" {
                        ReminderManager.shared.scheduleReminder(programTitle: p.title, channelName: c.name, startTime: p.start) } }
                }
                if refreshAt > 0, !refreshed, Date().timeIntervalSince(t0) > refreshAt, let server = ChannelStore.shared.activeServer {
                    refreshed = true; note("REFRESH"); await ChannelStore.shared.forceRefresh(servers: [server]); note("REFRESHED")
                }
                let r = ReminderManager.shared.activeReminders.values.map { "\\($0.channelName.suffix(1)):\\(minutes($0.startTime))" }.sorted()
                note("reminders \\(r.joined(separator: " ")) | guide \\(guide.joined(separator: " "))")
            }
        }
    }
}
""")
print('hook: reminders')
# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
