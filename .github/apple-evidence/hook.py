"""FORK-ONLY, runner copy only."""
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
            server.epgRetentionDays = 0
            context.insert(server)
            try? context.save()
            return
        }
''' + a))
print('hook: made-up Dispatcharr')

# Opens a settings page the way the rail does, once the channels are there. The remote does the rest.
p = pathlib.Path('Features/Settings/SettingsView.swift'); s = p.read_text()
a = '        NavigationStack(path: $navPath) { settingsContent }\n            .id(isChild)\n'; assert s.count(a) == 1, 'settings stack moved'
p.write_text(s.replace(a, a + """            .task {
                guard let page = UserDefaults.standard.string(forKey: "uiTestPage") else { return }
                while ChannelStore.shared.channels.isEmpty || ChannelStore.shared.activeServer == nil { try? await Task.sleep(for: .milliseconds(500)) }
                try? await Task.sleep(for: .seconds(20))
                guard navPath.isEmpty, let server = ChannelStore.shared.activeServer else { return }
                navPath.append(page == "livetv" ? SettingsRoute.category(.liveTV) : SettingsRoute.editServer(server.id))
            }
"""))
print('hook: settings page')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
