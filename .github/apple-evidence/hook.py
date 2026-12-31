"""FORK-ONLY, runner copy only, the same lines in both versions. Opens Manage Groups once the channels are there, as its button does,
and writes down the first channels of the list each time the app sorts them. Changes nothing else."""
import pathlib
p = pathlib.Path('Features/LiveTV/ChannelListView.swift'); s = p.read_text()
a = '        debugLog("[GROUP] filter group='; assert s.count(a) == 1, s.count(a)
s = s.replace(a, '''        UITestGroups.note(result.prefix(4).map(\\.name).joined(separator: ", "))
        if !result.isEmpty, UITestGroups.first() {
            Task { @MainActor in try? await Task.sleep(for: .seconds(8)); showManageGroups = true }
        }
''' + a)
p.write_text(s + '''
@MainActor enum UITestGroups {
    static var opened = false
    static var path: String? { UserDefaults.standard.string(forKey: "uiTestMarks") }
    static func first() -> Bool { guard path != nil, !opened else { return false }; opened = true; return true }
    static func note(_ s: String) {
        guard let path else { return }
        let line = Data((s + "\\n").utf8)
        if let h = FileHandle(forWritingAtPath: path) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: URL(fileURLWithPath: path)) }
    }
}
''')
print('hook: Manage Groups')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
