"""FORK-ONLY. Issue 182 on Apple TV: which cards does the app hand to Top Shelf?
top_shelf.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round: a new install of each build, one start; the app saves progress for made-up shows itself."""
import os, plistlib, subprocess, sys, time
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-shelf.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
got = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; marks = f'{out}/{plat}-{name}-marks.txt'; sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr
        p = sim('launch', udid, bid, '-uiTestM3U', 'http://127.0.0.1:8099/list.m3u', '-whatsNew.permanentlyDisabled', 'YES', '-dsyncUpgradeOfferDeclined', 'YES',
                '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-uiTestMarks', marks); assert p.returncode == 0, p.stderr
        text = ''
        for _ in range(60):
            time.sleep(3); text = open(marks).read() if os.path.exists(marks) else ''
            if 'DONE' in text: break
        else: say(f'{plat} {name}: NOT FINISHED')
        steps = [l[5:].split(': ') for l in text.splitlines() if l.startswith('STEP ')]; row = []
        for s in steps:
            cards = [c for c in s[-1].split(' | ') if c]; row.append((': '.join(s[:-1]), cards)); say(f'{plat} {name}: {row[-1][0]} -> {len(cards)} cards: {s[-1]}')
        got[build].append(row); sim('terminate', udid, bid)
def faults(row):
    last = row[-1][1]; n = lambda x: sum(c.startswith(f'Show {x} ') for c in last)
    return {'more than one card for show A': n('A') > 1, 'a card for show C, never watched': n('C') > 0, 'no next episode for show B': not any(c.startswith('Show B E2') for c in last), 'no movie': 'Movie at 900000' not in last}
full = all(len(v) == rounds and all(len(x) == 6 for x in v) for v in got.values())
if full:
    for b, v in got.items():
        for k in faults(v[0]): say(f'{plat} {b}: {k}: {sum(faults(x)[k] for x in v)} of {len(v)} rounds')
ok = full and all(faults(x)['more than one card for show A'] for x in got['parent']) and not any(any(faults(x).values()) for x in got['fix'])
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
