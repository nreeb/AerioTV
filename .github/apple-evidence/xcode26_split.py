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

# The same for the Movies page, which is longer on EnhancedMain than on the parent's main.
p = pathlib.Path('Features/VOD/MoviesView.swift'); s = p.read_text()
top = '        NavigationStack(path: $navPath) {\n            ZStack {\n'; prop = '    private var vodPageContent: some View {\n'; end = '\n        }\n    }\n\n    #if os(tvOS)\n    /// Looks up a movie by ID'
assert s.count(prop) == 1 and s.count(end) == 1
a = s.index(prop); i = s.index(top, a) + len(top) - len('            ZStack {\n'); j = s.index(end, i); body = s[i:j]
cuts = ['            .task(id: libraryKey) {\n', '            .onChange(of: watchlistKey) {', '            .onChange(of: searchText) {', '            .onReceive(MediaBrowsePick.shared.$openItem) {']
for c in cuts: assert body.count('\n' + c) == 1, c
parts = []
for c in cuts:
    k = body.index('\n' + c) + 1; parts.append(body[:k]); body = body[k:]
parts.append(body)
for x in parts: assert x.count('#if') == x.count('#endif') and x.count('{') == x.count('}'), 'cut inside a block'
s = s[:i] + f'            vodPagePart{len(parts)}\n' + s[j + 1:]
new = ''
for n, x in enumerate(parts, 1): new += f'    private var vodPagePart{n}: some View {{\n' + (f'            vodPagePart{n - 1}\n' if n > 1 else '') + x.rstrip('\n') + '\n    }\n\n'
mark = '    #if os(tvOS)\n    /// Looks up a movie by ID'; assert s.count(mark) == 1
p.write_text(s.replace(mark, new + mark))
print('Movies page: cut into', [x.count('\n') for x in parts], 'lines')
