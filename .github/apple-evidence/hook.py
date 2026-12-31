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
            server.vodEnabled = true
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
# The clock starts where the player takes the Back press that closes it, and stops where the guide itself says it has the focus again.
a = '    func scheduleMinimize(_ body: @escaping @MainActor () -> Void) {\n'; put(H, a, a + '        UITestBack.pressed()\n')
a = '        debugLog("[HMP] applyMinimized from \\(caller):\\(line) wasMinimized=\\(isMinimized)")\n'; put(H, a, a + '        UITestBack.leaves()\n')
a = '                    debugLog("[FOCUS] guide refocus landed (epg): channel='; put('Features/LiveTV/EPGGuideView.swift', a, '                    UITestBack.landed(focusedProgramID == target)\n' + a)
# Once everything is loaded it opens the tabs one after the other through the same value the tab bar sets, or none.
a = '            ChannelListView()\n                .aerioPadHidesSystemTabBar()\n'
put(H, a, a + '                .onAppear { UITestBack.tabs({ showMoviesTab && showSeriesTab }) { selectedTab = $0 } }\n')
p = pathlib.Path(H); p.write_text(p.read_text() + '''
/// CI only, never committed. One line for each event to the file named by -uiTestMarks.
@MainActor final class UITestBack: NSObject {
    static let shared = UITestBack()
    private var file: FileHandle?, started = false, link: CADisplayLink?
    private var press = 0.0, left = 0.0, land = 0.0, last = 0.0, worst = 0.0, onCell = false, busy = false
    static var now: Double { ProcessInfo.processInfo.systemUptime * 1000 }
    static func mark(_ s: String) {
        if shared.file == nil, let path = UserDefaults.standard.string(forKey: "uiTestMarks") {
            FileManager.default.createFile(atPath: path, contents: nil); shared.file = FileHandle(forWritingAtPath: path)
        }
        shared.file?.write(Data((s + "\\n").utf8))
    }
    static var loading: Bool { let v = VODStore.shared; return v.isLoadingMovies || v.isLoadingSeries || v.isRefillingMovies || v.isRefillingSeries }
    static func pressed() {
        let s = shared; s.busy = loading; s.press = now; s.left = 0; s.land = 0; s.last = now; s.worst = 0
        s.link?.invalidate(); s.link = CADisplayLink(target: s, selector: #selector(tick)); s.link?.add(to: .main, forMode: .common)
    }
    static func leaves() { if shared.press > 0, shared.left == 0 { shared.left = now } }
    static func landed(_ ok: Bool) { if shared.press > 0, shared.land == 0 { shared.land = now; shared.onCell = ok } }
    /// Every frame: the longest time without one, up to a second after the guide has the focus.
    @objc private func tick() {
        let t = Self.now; worst = max(worst, t - last); last = t
        guard land > 0, t - land > 1000 else { return }
        Self.mark(String(format: "BACK guide after %.0f ms, player left after %.0f ms, longest without a frame %.0f ms, on the channel: %@, library loading: %@", land - press, left - press, worst, onCell ? "yes" : "NO", busy || Self.loading ? "yes" : "no"))
        press = 0; link?.invalidate(); link = nil
    }
    static func tabs(_ ready: @escaping @MainActor () -> Bool, _ open: @escaping @MainActor (AppTab) -> Void) {
        guard !shared.started else { return }
        shared.started = true
        Task { @MainActor in
            for _ in 0..<240 where !ready() || ChannelStore.shared.channels.isEmpty { try? await Task.sleep(for: .milliseconds(500)) }
            mark("LOADED tabs there: \\(ready()), channels \\(ChannelStore.shared.channels.count)")
            try? await Task.sleep(for: .seconds(30))
            if UserDefaults.standard.bool(forKey: "uiTestTabs") {
                for t in [AppTab.movies, .tvShows, .settings] { open(t); mark("TAB \\(t.rawValue)"); try? await Task.sleep(for: .seconds(12)) }
                open(.liveTV); mark("TAB back"); try? await Task.sleep(for: .seconds(5))
            } else { try? await Task.sleep(for: .seconds(41)) }
            // Until the library has not been loading for 20 s in a row, at most 200 s; then a minute more, the same in both ways.
            var quiet = 0, waited = 0
            while quiet < 20, waited < 200 { try? await Task.sleep(for: .seconds(1)); waited += 1; quiet = loading ? 0 : quiet + 1 }
            mark("LIBRARY quiet: \\(quiet >= 20 ? "yes" : "NO") after \\(waited) s")
            try? await Task.sleep(for: .seconds(60))
            mark("GO")
        }
    }
}
''')
print('hook: Back is timed')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
