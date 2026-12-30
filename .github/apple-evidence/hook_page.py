"""FORK-ONLY, runner copy only. Run before each build, because the build step puts the fix's own files back. -uiTestHelp YES opens the list as a tap does."""
import pathlib
p = pathlib.Path('Features/LiveTV/RecordHelpRow.swift')
if p.exists():
    s = p.read_text(); a = '        .buttonStyle(.plain)\n'; assert s.count(a) == 1
    if 'uiTestHelp' not in s: p.write_text(s.replace(a, a + '        .task { if UserDefaults.standard.bool(forKey: "uiTestHelp") { try? await Task.sleep(for: .seconds(8)); showHelp = true } }\n'))
    print('hook: list')
