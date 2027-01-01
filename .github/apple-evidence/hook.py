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
    private var cpu = 0.0, cpuLand = 0.0, busyMs = 0.0, press = 0.0, left = 0.0, land = 0.0, last = 0.0, worst = 0.0, onCell = false, busy = false
    /// What the main thread itself has worked, in ms: other work on the Mac does not count.
    static var work: Double { Double(clock_gettime_nsec_np(CLOCK_THREAD_CPUTIME_ID)) / 1_000_000 }
    static var now: Double { ProcessInfo.processInfo.systemUptime * 1000 }
    static func mark(_ s: String) {
        if shared.file == nil, let path = UserDefaults.standard.string(forKey: "uiTestMarks") {
            FileManager.default.createFile(atPath: path, contents: nil); shared.file = FileHandle(forWritingAtPath: path)
        }
        shared.file?.write(Data((s + "\\n").utf8))
    }
    static var loading: Bool { let v = VODStore.shared; return v.isLoadingMovies || v.isLoadingSeries || v.isRefillingMovies || v.isRefillingSeries }
    static func pressed() {
        let s = shared; s.busy = loading; s.press = now; s.left = 0; s.land = 0; s.last = now; s.worst = 0; s.busyMs = 0; s.cpu = work; s.cpuLand = 0; UITestCount.n = [:]
        s.link?.invalidate(); s.link = CADisplayLink(target: s, selector: #selector(tick)); s.link?.add(to: .main, forMode: .common)
    }
    static func leaves() { if shared.press > 0, shared.left == 0 { shared.left = now } }
    static func landed(_ ok: Bool) { if shared.press > 0, shared.land == 0 { shared.land = now; shared.cpuLand = work; shared.onCell = ok } }
    /// Every frame: the longest time without one, up to a second after the guide has the focus.
    @objc private func tick() {
        let t = Self.now; worst = max(worst, t - last); if t - last > 34 { busyMs += t - last - 17 }; last = t
        guard land > 0, t - land > 1000 else { return }
        Self.mark(String(format: "BACK guide after %.0f ms, player left after %.0f ms, longest without a frame %.0f ms, on the channel: %@, library loading: %@", land - press, left - press, worst, onCell ? "yes" : "NO", busy || Self.loading ? "yes" : "no"))
        Self.mark(String(format: "BUILT mode=\(UITestHold.mode) frames missed %.0f ms, worked=%.0f workedAll=%.0f ", busyMs, cpuLand - cpu, Self.work - cpu) + UITestCount.n.filter { ["MainTabView", "ChannelListView", "MoviesView", "SettingsView", "GuideProgramCell", "GuideCanvasRow", "GuideChannelRow", "pub:nowPlaying"].contains($0.key) }.sorted { $0.key < $1.key }.map { "\\($0.key)=\\($0.value)" }.joined(separator: " "))
        UITestHold.n += 1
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
                let only = UserDefaults.standard.string(forKey: "uiTestOnly") ?? ""
                for t in only == "movi" ? [AppTab.movies] : only == "sett" ? [.settings] : [AppTab.movies, .tvShows, .settings] { open(t); mark("TAB \\(t.rawValue)"); try? await Task.sleep(for: .seconds(12)) }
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

# Which of the ways to leave the hidden tabs alone is on: 0 none (as the parent), 1 not rebuilt with the parent view, 2 that and disabled while hidden.
a = 'private struct LazyTabContent<Content: View>: View {\n'; put(H, a, 'private struct LazyTabContent<Content: View>: View, Equatable {\n    nonisolated static func == (a: Self, b: Self) -> Bool { UITestHold.mode >= 1 && !a.isSelected && !b.isSelected }\n')
a = '                content()\n            } else {\n                Color.appBackground\n'; put(H, a, a.replace('content()\n', 'content().disabled(UITestHold.mode == 2 && !isSelected)\n'))
p = pathlib.Path(H); s = p.read_text()
a = '                }\n                    .aerioPadHidesSystemTabBar()\n'; assert s.count(a) == 2, s.count(a)
s = s.replace(a, '                }\n                    .equatable()\n                    .aerioPadHidesSystemTabBar()\n')
a = """            SettingsView(selectedTab: $selectedTab,
                         isSubviewPushed: $isSettingsSubviewPushed,
                         popRequested: $settingsPopRequested)
"""; assert s.count(a) == 1
s = s.replace(a, '            LazyTabContent(isSelected: selectedTab == .settings) {\n' + a + '            }\n            .equatable()\n')
p.write_text(s + """
/// Old and new take turns within one start of the app: old, new, new, old, and the other way round when -uiTestHold is 1.
enum UITestHold {
    nonisolated(unsafe) static var n = 0
    nonisolated static let first = UserDefaults.standard.integer(forKey: "uiTestHold")
    nonisolated static var mode: Int { ([0, 1, 1, 0][n % 4] + first) % 2 }
}
""")
# How often each screen is built again between the press and a second after the guide has the focus.
a = '    static func body(_ name: String, key: String? = nil) {\n'; put('App/DebugLogger.swift', a, a + '        UITestCount.n[name, default: 0] += 1\n')
p = pathlib.Path('App/DebugLogger.swift'); p.write_text(p.read_text() + '\n@MainActor enum UITestCount { static var n: [String: Int] = [:] }\n')
p = pathlib.Path('Features/Settings/SettingsView.swift'); s = p.read_text(); a = '    var body: some View {\n'; i = s.index(a) + len(a)
p.write_text(s[:i] + '        let _ = TabProbe.body("SettingsView")\n' + s[i:])
print('hook: hidden tabs can be left alone, and every rebuild is counted')
