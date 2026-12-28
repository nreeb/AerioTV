"""FORK-ONLY, runner copy only, the same lines in both versions. Saves watch progress the way the player does, for made-up shows, and writes
down what the app hands to Top Shelf after each step. Changes nothing else."""
import pathlib
p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
a = '        debugLog("🔐 TopShelf: syncContinueWatching, '; assert s.count(a) == 1, s.count(a)
s = s.replace(a, '        UITestShelf.last = vodEntries.map { "\\($0["title"] ?? "?") at \\($0["positionMs"] ?? "?")" }\n' + a)
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'; assert s.count(a) == 1, 'onAppear moved'
s = s.replace(a, a + '            UITestShelf.run()\n')
p.write_text(s + '''
@MainActor enum UITestShelf {
    static var last: [String] = []
    static var started = false
    static func note(_ s: String) {
        guard let path = UserDefaults.standard.string(forKey: "uiTestMarks") else { return }
        let line = Data((s + "\\n").utf8)
        if let h = FileHandle(forWritingAtPath: path) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: URL(fileURLWithPath: path)) }
    }
    /// The player's own call: an episode with the episodes after it.
    static func play(_ show: String, _ e: Int, at ms: Int32, done: Bool = false) {
        let next = (e + 1..<e + 3).map { UpNextEntry(vodID: "\\(show)\\($0)", title: "Show \\(show) E\\($0)", posterURL: nil, streamURL: nil, seasonNumber: 1, episodeNumber: $0) }
        WatchProgressManager.save(vodID: "\\(show)\\(e)", title: "Show \\(show) E\\(e)", positionMs: ms, durationMs: ms == 0 ? 0 : 1_800_000, vodType: "episode", isFinished: done,
                                  serverID: "test", seriesID: show, seasonNumber: 1, episodeNumber: e, upNextQueue: String(data: (try? JSONEncoder().encode(next)) ?? Data(), encoding: .utf8))
    }
    static func run() {
        guard UserDefaults.standard.string(forKey: "uiTestMarks") != nil, !started else { return }
        started = true
        Task { @MainActor in
            @MainActor func step(_ what: String, _ body: @MainActor () -> Void) async {
                body(); try? await Task.sleep(for: .seconds(3)); note("STEP \\(what): " + last.joined(separator: " | "))
            }
            try? await Task.sleep(for: .seconds(10))
            await step("A: part of E1 watched") { play("A", 1, at: 600_000) }
            await step("A: then part of E2 too") { play("A", 2, at: 300_000) }
            await step("A: then part of E3 too") { play("A", 3, at: 200_000) }
            await step("B: E1 finished") { play("B", 1, at: 1_790_000, done: true) }
            await step("C: Play pressed, nothing watched") { play("C", 1, at: 0) }
            await step("a movie, part watched") { WatchProgressManager.save(vodID: "m1", title: "Movie", positionMs: 900_000, durationMs: 5_400_000, serverID: "test") }
            note("DONE")
        }
    }
}
''')
print('hook: watch progress')

# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
