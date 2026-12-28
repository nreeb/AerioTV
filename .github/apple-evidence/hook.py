"""FORK-ONLY, runner copy only, the same lines in both versions. Writes down the line the channel list shows when a load has failed."""
import pathlib
p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'; assert s.count(a) == 1, 'onAppear moved'
p.write_text(s.replace(a, a + '            UITestErrors.run()\n') + '''
@MainActor enum UITestErrors {
    static var started = false
    static func run() {
        guard UserDefaults.standard.bool(forKey: "uiTestErrors"), !started else { return }
        started = true
        Task { @MainActor in
            var last = ""
            while true {
                let store = ChannelStore.shared
                let now = (store.isLoading ? "WAIT " : "END ") + (store.error ?? "")
                if store.error != nil, now != last { last = now; FileHandle.standardError.write(Data(("[ERRORS] " + now + "\\n").utf8)) }
                try? await Task.sleep(for: .milliseconds(200))
            }
        }
    }
}
''')
print('hook: writes down the error line')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
