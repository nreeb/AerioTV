"""FORK-ONLY, runner copy only."""
import pathlib, re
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
            server.epgRetentionDays = 1
            context.insert(server)
            try? context.save()
            return
        }
''' + a))
print('hook: made-up Dispatcharr')

def put(path, a, b):
    p = pathlib.Path(path); s = p.read_text(); assert s.count(a) == 1, (path, a, s.count(a)); p.write_text(s.replace(a, b))
H = 'Features/Home/HomeView.swift'
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'; put(H, a, a + '            UITestBlackout.run()\n')
p = pathlib.Path(H); p.write_text(p.read_text() + '''
/// CI only, never committed. Opens the channel named by -uiTestChannel; one line for each message of the check to the file named by -uiTestMarks.
@MainActor enum UITestBlackout {
    static var file: FileHandle?, started = false
    static func mark(_ s: String) {
        if file == nil, let path = UserDefaults.standard.string(forKey: "uiTestMarks") {
            FileManager.default.createFile(atPath: path, contents: nil); file = FileHandle(forWritingAtPath: path)
        }
        file?.write(Data((String(format: "%.2f ", Date().timeIntervalSince1970) + s + "\\n").utf8))
    }
    static func run() {
        guard !started, let number = UserDefaults.standard.string(forKey: "uiTestChannel") else { return }
        started = true
        Task { @MainActor in
            for _ in 0..<240 where ChannelStore.shared.channels.count < 4 { try? await Task.sleep(for: .milliseconds(500)) }
            try? await Task.sleep(for: .seconds(3))
            guard let c = ChannelStore.shared.channels.first(where: { $0.name == "Channel \\(number)" }) else { mark("NO CHANNEL"); return }
            mark("OPEN"); NowPlayingManager.shared.tuneDirect(c)
        }
    }
}
''')
# The check's own words, as the viewer sees them.
s = pathlib.Path('App/BlackoutCheck.swift').read_text(); m = re.search(r'    private func say\(_ (\w+): String\?[^\n]*\{\n', s); assert m, 'say moved'
put('App/BlackoutCheck.swift', m[0], m[0] + f'        if let {m[1]} {{ UITestBlackout.mark("SAYS " + {m[1]}) }}\n')
print('hook: opens a channel, writes the messages')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
