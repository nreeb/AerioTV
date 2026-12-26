"""FORK-ONLY. Notes the season of the episode rows on screen. The fix changes this file, so it runs once for each version, before its build."""
import pathlib
p = pathlib.Path('Features/VOD/VODDetailView.swift'); s = p.read_text()
for a, b in (('                    ForEach(episodes) { ep in\n                        episodeRow(ep)\n',
              '                    ForEach(episodes) { ep in\n                        episodeRow(ep).onAppear { UITestShow.season = ep.seasonNumber }\n'),
             ('                // Season picker\n                if series.seasons.count > 1 {\n',
              '                Color.clear.frame(height: 1).background(GeometryReader { g in Color.clear.onAppear { UITestShow.pickerY = g.frame(in: .global).minY } })\n                if series.seasons.count > 1 {\n')):
    assert s.count(a) == 1, (a, s.count(a))
    s = s.replace(a, b)
p.write_text(s); print('hook: the season on screen')
