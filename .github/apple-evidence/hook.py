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


# Opens Show 1 the way a tap does, by pushing it on the screen's own stack, and goes back again.
p = pathlib.Path('Features/VOD/MoviesView.swift'); s = p.read_text()
a = 'refreshDispatcharrHeaders(); refreshHeroPages(); refreshWatchlistItems()\n'
assert s.count(a) == 1, a
s = s.replace(a, a.rstrip('\n') + '; uiTestShow()\n')
p.write_text(s + '''
@MainActor enum UITestShow {
    static var started = false
    static var season = 0
    static var pickerY: CGFloat = 0
    static func say(_ s: String) { FileHandle.standardError.write(Data(("[SHOW] " + s + "\\n").utf8)) }
    #if os(iOS)
    /// Brings the season row into view for the picture. Changes nothing else.
    static func scrollToSeasons() {
        func find(_ v: UIView) -> UIScrollView? {
            if let s = v as? UIScrollView, s.contentSize.height > s.bounds.height + 1, s.bounds.height > 400, s.window != nil { return s }
            for c in v.subviews.reversed() { if let s = find(c) { return s } }
            return nil
        }
        let window = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\\.windows).first(where: \\.isKeyWindow)
        guard let window, let s = find(window), pickerY > 250 else { return }
        s.setContentOffset(CGPoint(x: 0, y: min(s.contentOffset.y + pickerY - 250, s.contentSize.height - s.bounds.height)), animated: false)
    }
    #endif
}
extension MoviesView {
    func uiTestShow() {
        let args = ProcessInfo.processInfo.arguments
        guard kind == .series, !UITestShow.started, let i = args.firstIndex(of: "-uiTestShow"), i + 1 < args.count else { return }
        UITestShow.started = true
        let mode = args[i + 1]
        Task { @MainActor in
            var item: VODDisplayItem?
            while item == nil {
                item = await vodStore.items(kind: .series, ids: ["1"])["1"]
                try? await Task.sleep(for: .milliseconds(500))
            }
            guard let item else { return }
            if mode == "mark" {
                WatchProgressManager.save(vodID: "1201", title: "Show 1", positionMs: 0, durationMs: 0, vodType: "episode", isFinished: true,
                                          serverID: item.serverID.uuidString, seriesID: "1", seasonNumber: 2, episodeNumber: 1)
                try? await Task.sleep(for: .seconds(5))
                UITestShow.say("marked")
                return
            }
            try? await Task.sleep(for: .seconds(3))
            // Opens the page once and leaves it to the remote.
            if mode == "stay" { navPath.append(item); return }
            for n in 1...3 {
                UITestShow.season = 0
                navPath.append(item)
                try? await Task.sleep(for: .seconds(5))
                #if os(iOS)
                UITestShow.scrollToSeasons()
                #endif
                UITestShow.say("open \\(n) season \\(UITestShow.season)")
                try? await Task.sleep(for: .seconds(6))
                navPath = NavigationPath()
                try? await Task.sleep(for: .seconds(3))
            }
            UITestShow.say("done")
        }
    }
}
''')
print('hook: opens Show 1')

# The TV Shows tab comes once the saved shows are read; go there then.
p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'
assert s.count(a) == 1, 'onAppear moved'
p.write_text(s.replace(a, a + '''            if ProcessInfo.processInfo.arguments.contains("-uiTestShow") {
                Task { @MainActor in
                    while !isTabVisible(.tvShows) { try? await Task.sleep(for: .milliseconds(200)) }
                    selectedTab = .tvShows
                }
            }
'''))
print('hook: TV Shows tab')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
assert s.count(a) == 2, s.count(a)
p.write_text(s.replace(a, a.replace('6.0', '5.0')))
print('hook: remote-control test target')
