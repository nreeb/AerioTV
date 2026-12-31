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
                if ChannelStore.shared.channels.count == 10 { break }
                try? await Task.sleep(for: .milliseconds(500))
            }
            try? await Task.sleep(for: .seconds(3))
            say("channels \\(ChannelStore.shared.channels.count)")
            guard let first = ChannelStore.shared.channels.first(where: { $0.name == "Channel \\(mode ?? "")" }) else { return }
            NowPlayingManager.shared.tuneDirect(first)
        }
    }
    static var watched: ObjectIdentifier?
    /// Does the picture stand still? Looks at the player's own clock ten times a second, whatever the app says about it. Only looks.
    static func watch(_ player: AVPlayer) {
        guard mode != nil, watched != ObjectIdentifier(player) else { return }
        let id = ObjectIdentifier(player); watched = id
        Task { @MainActor [weak player] in
            var last = -1.0, moved = 0.0, begun = false, still = false, n = 0
            let line = { (t: Double, s: String) in FileHandle.standardError.write(Data(String(format: "[WATCH] %.2f %@\\n", t, s).utf8)) }
            while watched == id {
                guard let p = player else { return }
                let t = Date().timeIntervalSince1970, at = p.currentTime().seconds
                if at.isFinite, last >= 0, abs(at - last) > 0.03 {
                    if !begun { begun = true; line(t, "PICTURE") } else if still { line(t, "MOVES") }
                    still = false; moved = t
                } else if begun, !still, t - moved > 0.4 { still = true; line(moved, "STANDS") }
                if at.isFinite { last = at }
                n += 1
                if n % 100 == 0 { line(t, String(format: "at %.1f, in hand %.1f s", at, ((p.currentItem?.loadedTimeRanges.last?.timeRangeValue).map { CMTimeRangeGetEnd($0).seconds } ?? at) - at)) }
                try? await Task.sleep(for: .milliseconds(100))
            }
        }
    }
}
''')
p = pathlib.Path('App/PlayerView.swift'); s = p.read_text()
a = '        self.applyGravity = applyGravity\n        wireCommands(player)\n'; assert s.count(a) == 1, 'progress driver moved'
p.write_text(s.replace(a, a + '        UITestWalk.watch(player)\n'))
h = pathlib.Path('Features/Home/HomeView.swift'); t = h.read_text()
if 'import AVFoundation' not in t: h.write_text(t.replace('import SwiftUI\n', 'import SwiftUI\nimport AVFoundation\n', 1))
print('hook: opens a channel and watches the player clock')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
