"""FORK-ONLY, runner copy only. Xcode 26 gives up on the main screen's one long chain of modifiers ("unable to type-check this
expression in reasonable time"). This cuts the chain into four properties. Nothing is added, left out or put in another order."""
import pathlib
p = pathlib.Path('Features/Home/HomeView.swift'); s = p.read_text()
head = '    private var tabContentView: some View {\n'; end = '\n    }\n\n    /// Selects the Settings tab for'
assert s.count(head) == 1 and s.count(end) == 1
i = s.index(head); j = s.index(end, i); body = s[i + len(head):j]
cuts = ['        .onAppear {\n', '        .task(id: orchestratorKey) {\n', '        .liquidGlassTabBar()\n']
for c in cuts: assert body.count('\n' + c) == 1, c
parts = []
for c in cuts:
    k = body.index('\n' + c) + 1; parts.append(body[:k]); body = body[k:]
parts.append(body); names = ['tabContentPart1', 'tabContentPart2', 'tabContentPart3', 'tabContentView']; out = ''
for n, name in enumerate(names):
    out += f'    private var {name}: some View {{\n' + (f'        {names[n - 1]}\n' if n else '') + parts[n].rstrip('\n') + ('\n    }\n\n' if n < 3 else '')
p.write_text(s[:i] + out + s[j:])
print('main screen: cut into', [x.count('\n') for x in parts], 'lines')
