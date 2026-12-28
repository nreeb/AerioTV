"""FORK-ONLY, runner copy only, the same lines in both versions. A made-up Dispatcharr; opens channel 1 by itself; with "-uiTestWalk change" it goes to the next
channel, through the function the remote's button calls, 0.7 s after the app begins to read channel 1's status for its search (after 28 s of silence)."""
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

p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'; assert s.count(a) == 1, 'onAppear moved'
p.write_text(s.replace(a, a + '            UITestWalk.run()\n') + '''
@MainActor enum UITestWalk {
    static var started = false
    static var flipped = false
    static var opened = Date.distantFuture
    static var mode: String? { UserDefaults.standard.string(forKey: "uiTestWalk") }
    static func say(_ s: String) { FileHandle.standardError.write(Data(("[WALK] " + s + "\\n").utf8)) }
    static func run() {
        guard mode != nil, !started else { return }
        started = true
        Task { @MainActor in
            for _ in 0..<120 {
                if ChannelStore.shared.channels.count == 2, ChannelStore.shared.activeServer?.dispatcharrCanSwitchStream == true { break }
                try? await Task.sleep(for: .milliseconds(500))
            }
            try? await Task.sleep(for: .seconds(3))
            say("channels \\(ChannelStore.shared.channels.count), may switch \\(ChannelStore.shared.activeServer?.dispatcharrCanSwitchStream ?? false)")
            guard let first = ChannelStore.shared.channels.first else { return }
            opened = Date(); NowPlayingManager.shared.tuneDirect(first)
        }
    }
    static func statusAsked(_ uuid: String) {
        guard mode == "change", !flipped, uuid.hasSuffix("0001"), Date().timeIntervalSince(opened) > 25 else { return }
        flipped = true
        Task { @MainActor in try? await Task.sleep(for: .milliseconds(700)); say("next channel"); NowPlayingManager.shared.changeChannel(direction: 1) }
    }
}
''')
p = pathlib.Path('Networking/StreamingAPIs.swift'); s = p.read_text()
a = '        let url = try buildURL(path: "/proxy/ts/status/\\(channelUUID)")\n'; assert s.count(a) == 1, s.count(a)
p.write_text(s.replace(a, '        await UITestWalk.statusAsked(channelUUID)\n' + a))
print('hook: opens channel 1')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
