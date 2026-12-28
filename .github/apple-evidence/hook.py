"""FORK-ONLY, runner copy only, the same lines in both versions. Writes down the first channel of the list and how many
there are, each time the app sorts them. Changes nothing else."""
import pathlib
p = pathlib.Path('Features/LiveTV/ChannelListView.swift'); s = p.read_text()
a = '        debugLog("[GROUP] filter group='; assert s.count(a) == 1, s.count(a)
s = s.replace(a, '''        UITestGroups.note("\\(Date().timeIntervalSince1970) \\(result.count) \\(result.first?.name ?? "none")")
''' + a)
p.write_text(s + '''
@MainActor enum UITestGroups {
    static var path: String? { UserDefaults.standard.string(forKey: "uiTestMarks") }
    static func note(_ s: String) {
        guard let path else { return }
        let line = Data((s + "\\n").utf8)
        if let h = FileHandle(forWritingAtPath: path) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: URL(fileURLWithPath: path)) }
    }
}
''')
print('hook: channel list')
