"""FORK-ONLY, runner copy only. Opens the channel named by -uiTestWalk <number> by itself."""
import pathlib
p = pathlib.Path('App/AerioApp.swift'); s = p.read_text()
a = '        guard let m3u = argument("-uiTestM3U") else { return }\n'
assert s.count(a) == 1, 'the playlist hook is not there'
p.write_text(s.replace(a, '''        if let base = argument("-uiTestDispatcharr") {
            let context = ModelContext(container)
            let existing = (try? context.fetch(FetchDescriptor<ServerConnection>())) ?? []
            if existing.contains(where: { $0.baseURL == base }) { return }
            let server = ServerConnection(name: "Test Server", type: .dispatcharrAPI, baseURL: base, apiKey: "testkey", isActive: true)
            server.isVerified = true
            server.lastConnected = Date()
            server.vodEnabled = false
            server.epgRetentionDays = 3
            context.insert(server)
            try? context.save()
            return
        }
''' + a))
print('hook: made-up Dispatcharr')

# The DVR tab only shows with a recording in it. -uiTestDVR YES shows it empty.
p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
for v in ('tabShowRecordings', 'hasRecordings'):
    a = '    private var showRecordingsTab: Bool { ' + v + ' }\n'; assert s.count(a) == 1, 'recordings tab moved'
    s = s.replace(a, a.replace(v, v + ' || UserDefaults.standard.bool(forKey: "uiTestDVR")'))
p.write_text(s)
# -uiTestHelp YES opens the list as a tap does.
p = pathlib.Path('Features/LiveTV/RecordHelpRow.swift')
if p.exists():
    s = p.read_text(); a = '        .buttonStyle(.plain)\n'; assert s.count(a) == 1
    p.write_text(s.replace(a, a + '        .task { if UserDefaults.standard.bool(forKey: "uiTestHelp") { try? await Task.sleep(for: .seconds(8)); showHelp = true } }\n'))
print('hook: empty DVR tab, list')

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

# -uiTestChrome YES keeps the player's controls on screen, as after a tap.
p = pathlib.Path('Features/Multiview/MultiviewContainerView.swift'); s = p.read_text()
for a in ('    @Published var isVisible: Bool = false\n', '    @Published private(set) var isPinned: Bool = false\n'):
    assert s.count(a) == 1, 'controls moved'
    s = s.replace(a, a.replace('= false', '= UserDefaults.standard.bool(forKey: "uiTestChrome")'))
a = '        guard isPinned != shouldPin else { return }\n'; assert s.count(a) == 1, 'pin moved'
s = s.replace(a, '        if UserDefaults.standard.bool(forKey: "uiTestChrome") { return }\n' + a)
p.write_text(s); print('hook: controls stay up')
