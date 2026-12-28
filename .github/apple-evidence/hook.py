"""FORK-ONLY, runner copy only. Opens the channel named by -uiTestWalk <number> by itself."""
import pathlib
p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'; assert s.count(a) == 1, 'onAppear moved'
p.write_text(s.replace(a, a + '            UITestWalk.run()\n') + '''
@MainActor enum UITestWalk {
    static var started = false
    static var mode: String? { UserDefaults.standard.string(forKey: "uiTestWalk") }
    static func say(_ s: String) { FileHandle.standardError.write(Data(("[WALK] " + s + "\\n").utf8)) }
    static func run() {
        guard mode != nil, !started else { return }
        started = true
        Task { @MainActor in
            for _ in 0..<120 {
                if ChannelStore.shared.channels.count == 5 { break }
                try? await Task.sleep(for: .milliseconds(500))
            }
            try? await Task.sleep(for: .seconds(3))
            say("channels \\(ChannelStore.shared.channels.count)")
            guard let first = ChannelStore.shared.channels.first(where: { $0.name == "Channel \\(mode ?? "")" }) else { return }
            NowPlayingManager.shared.tuneDirect(first)
        }
    }
}
''')
print('hook: opens a channel')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
