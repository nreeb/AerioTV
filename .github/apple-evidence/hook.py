"""FORK-ONLY. Adds a made-up Dispatcharr playlist to the runner's checkout, never committed. Used after inject_hooks.py."""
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
            server.epgRetentionDays = 3
            context.insert(server)
            try? context.save()
            return
        }
''' + a))
print('hook: made-up Dispatcharr')

# Picks a movie group the way a tap does, by setting the screen's own selection, and says when the grid holds it.
p = pathlib.Path('Features/VOD/MoviesView.swift'); s = p.read_text()
for a, b in (('                    derived = result\n                    pendingDerived = nil\n',
              '                    derived = result\n                    pendingDerived = nil\n                    if kind == .movie { UITestPicks.shown = (genre ?? "All", result.library.count) }\n'),
             ('refreshDispatcharrHeaders(); refreshHeroPages(); refreshWatchlistItems()\n', 'refreshDispatcharrHeaders(); refreshHeroPages(); refreshWatchlistItems(); uiTestPicks()\n')):
    assert s.count(a) == 1, a
    s = s.replace(a, b)
p.write_text(s + '''
@MainActor enum UITestPicks {
    static var started = false
    static var shown: (group: String, count: Int) = ("", 0)
    static func say(_ s: String) { FileHandle.standardError.write(Data(("[PICKS] " + s + "\\n").utf8)) }
    /// Milliseconds until the grid holds `group`, or nil after a minute.
    static func until(_ group: String) async -> Double? {
        let t = CFAbsoluteTimeGetCurrent()
        while shown.group != group {
            if CFAbsoluteTimeGetCurrent() - t > 60 { return nil }
            try? await Task.sleep(for: .milliseconds(4))
        }
        return (CFAbsoluteTimeGetCurrent() - t) * 1000
    }
}
extension MoviesView {
    func uiTestPicks() {
        let args = ProcessInfo.processInfo.arguments
        guard kind == .movie, !UITestPicks.started, let i = args.firstIndex(of: "-uiTestPicks"), i + 1 < args.count, let tries = Int(args[i + 1]) else { return }
        UITestPicks.started = true
        Task { @MainActor in
            while UITestPicks.shown.count == 0 { try? await Task.sleep(for: .milliseconds(200)) }
            try? await Task.sleep(for: .seconds(30))
            UITestPicks.say("the grid holds \\(UITestPicks.shown.count) movies")
            for n in 1...tries {
                for afterAll in [false, true] {
                    selectedGenre = "Group 02"
                    guard await UITestPicks.until("Group 02") != nil else { UITestPicks.say("TIMEOUT"); continue }
                    try? await Task.sleep(for: .seconds(1))
                    if afterAll { selectedGenre = nil; try? await Task.sleep(for: .milliseconds(100)) }
                    UITestPicks.shown.group = ""
                    selectedGenre = "Group 03"
                    let ms = await UITestPicks.until("Group 03")
                    UITestPicks.say("try \\(n) \\(afterAll ? "after" : "alone") \\(ms.map { String(format: "%.0f", $0) } ?? "TIMEOUT") ms, \\(UITestPicks.shown.count) movies")
                    try? await Task.sleep(for: .milliseconds(500))
                }
            }
            UITestPicks.say("done")
        }
    }
}
''')
print('hook: group picks')

# The Movies tab comes once the saved movies are read; go there then.
p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'
assert s.count(a) == 1, 'onAppear moved'
p.write_text(s.replace(a, a + """            if ProcessInfo.processInfo.arguments.contains("-uiTestPicks") {
                Task { @MainActor in
                    while !isTabVisible(.movies) { try? await Task.sleep(for: .milliseconds(200)) }
                    selectedTab = .movies
                }
            }
"""))
print('hook: Movies tab')
