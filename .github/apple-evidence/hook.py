"""FORK-ONLY. Time stamps for the player's controls and for the focus itself, on the runner's checkout, never committed. After inject_hooks.py."""
import pathlib
def put(path, a, b, n=1):
    p = pathlib.Path(path); s = p.read_text(); assert s.count(a) == n, (path, a, s.count(a)); p.write_text(s.replace(a, b))
C = 'Features/Multiview/MultiviewContainerView.swift'; O = 'Features/Multiview/PlaybackChromeOverlay.swift'
a = '            nowPlaying.chromeIsVisible = visible\n'
put(C, a, '            UITestMarks.mark(visible ? "SHOW" : "HIDE")\n' + a)
a = '            guard chromeState.lastReason == "tap" else { return }\n'
put(O, a, '            UITestMarks.mark("ROW-APPEARS reason=\\(chromeState.lastReason)")\n' + a)
a = 'debugLog("[CHROME] focus -> Pause (chrome opened by Select)")'
put(O, a, 'UITestMarks.mark("ROW-MOVED-FOCUS"); ' + a)
a = '            if new != nil { chromeState.reportInteraction() }\n'
put(O, a, '            UITestMarks.mark("CELL \\(new.map { String(describing: $0) } ?? "none")")\n' + a)
p = pathlib.Path(C); p.write_text(p.read_text() + '''
/// CI only, never committed. One line for each event, in ms, to the file named by -uiTestMarks. MOVED is UIKit's own report that the focus moved.
@MainActor final class UITestMarks: NSObject {
    static let shared = UITestMarks()
    private let file: FileHandle?
    private override init() {
        let path = UserDefaults.standard.string(forKey: "uiTestMarks") ?? ""
        if !path.isEmpty { FileManager.default.createFile(atPath: path, contents: nil) }
        file = path.isEmpty ? nil : FileHandle(forWritingAtPath: path)
        super.init()
        NotificationCenter.default.addObserver(self, selector: #selector(moved(_:)), name: UIFocusSystem.didUpdateNotification, object: nil)
    }
    static func mark(_ s: String) {
        let t = ProcessInfo.processInfo.systemUptime * 1000
        shared.file?.write(Data((String(format: "%.1f ", t) + s + "\\n").utf8))
    }
    @objc private func moved(_ note: Notification) {
        let next = (note.userInfo?[UIFocusSystem.focusUpdateContextUserInfoKey] as? UIFocusUpdateContext)?.nextFocusedItem
        let f = next?.frame ?? .zero
        Self.mark("MOVED \\(Int(f.width))x\\(Int(f.height))")
    }
}
''')
print('hook: time stamps')
# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
put('Aerio.xcodeproj/project.pbxproj', a, a.replace('6.0', '5.0'), 2); print('hook: remote-control test target')
