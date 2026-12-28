"""FORK-ONLY. Issue 271 on Apple TV: a channel with good sound and a damaged picture. Does the app ever say so? And are good channels left alone?
black_picture.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>"""
import json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-black.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
WHAT = {3: ('damaged picture', 120), 4: ('whole', 60), 5: ('cut, the next is good', 60)}
got = {}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr
        for n in (3, 4, 5) if build == 'fix' else (3,):
            what, long = WHAT[n]; name = f'{build}-round{r}-channel{n}'; ask('/ctl/reset'); f = f'{out}/{plat}-{name}.log'
            p = sim('launch', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestM3U', 'http://127.0.0.1:8099/list.m3u', '-whatsNew.permanentlyDisabled', 'YES',
                    '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-uiTestWalk', str(n)); assert p.returncode == 0, p.stderr
            t0 = time.time(); start = card = None
            while time.time() - t0 < 100 and not start: time.sleep(0.5); start = next((e[0] for e in ask('/ctl/log') if e[1] == 'sends'), None)
            if not start: say(f'{plat} {name}, {what}: NOT OPENED'); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-not-opened.png'); continue
            shots = list(range(10, long + 1, 10))
            while time.time() < start + long + 1:
                if not card and 'card, no automatic retry' in open(f, errors='replace').read(): card = time.time() - start
                if shots and time.time() >= start + shots[0]: sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-{shots.pop(0):03d}s.png')
                time.sleep(0.5)
            opened = sum(e[1] == 'open' for e in ask('/ctl/log')); got.setdefault((build, n), []).append((card, opened))
            say(f'{plat} {name}, {what}: ' + (f'the message came after {card:.0f} s' if card else f'no message in {long} s') + f'; the channel was opened {opened} times')
            sim('terminate', udid, bid); time.sleep(3)
g = lambda b, n: got.get((b, n), [])
for (b, n), v in got.items(): say(f'{plat} {b}, {WHAT[n][0]}: message {sum(bool(c) for c, _ in v)} of {len(v)} times')
ok = all(len(g(*k)) == rounds for k in (('parent', 3), ('fix', 3), ('fix', 4), ('fix', 5))) and not any(c for c, _ in g('parent', 3)) and all(c for c, _ in g('fix', 3)) \
    and all(not c and o == 1 for c, o in g('fix', 4)) and all(not c and o == 2 for c, o in g('fix', 5))
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
