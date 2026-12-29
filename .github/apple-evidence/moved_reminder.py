"""FORK-ONLY. Issue 237 on Apple TV: does a reminder follow its program when the guide moves it?
moved_reminder.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round: a new install, four reminders set with the app's own call, the app closed, the guide changed on the server, the app opened again, then a refresh by hand."""
import json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-reminders.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
WHAT = {'1': 'moved 30 minutes later', '2': 'moved 30 minutes earlier', '3': 'moved 2 hours later (too far)', '4': 'not moved'}
NEW, STAY = {'1': 30, '2': -30, '3': 0, '4': 0}, {c: 0 for c in WHAT}; got = {'parent': [], 'fix': []}
def lines(f): return open(f, errors='replace').read().splitlines() if os.path.exists(f) else []
def where(l, part): return {x.split(':')[0]: int(x.split(':')[1]) for x in l.split(' | ')[part].split()[1:]} if l else {}
def wait(f, ok, long):
    t = time.time()
    while time.time() - t < long:
        l = lines(f)
        if ok(l): return l
        time.sleep(1)
    return lines(f)
last = lambda l: next((x for x in reversed(l) if x.startswith('reminders')), '')
def launch(name, base, *more):
    f = f'{out}/{plat}-{name}'; p = sim('launch', f'--stdout={f}.log', f'--stderr={f}.log', udid, bid, '-uiTestM3U', 'http://127.0.0.1:8099/list.m3u', '-uiTestEPG', 'http://127.0.0.1:8099/guide.xml', '-whatsNew.permanentlyDisabled', 'YES',
        '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-uiTestMarks', f'{f}-marks.txt', '-uiTestBase', str(base), *more); assert p.returncode == 0, p.stderr
    return f'{f}-marks.txt'
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr
        base = ask('/ctl/start')['base']; f = launch(f'{name}-set', base, '-uiTestSet', 'YES')
        l = wait(f, lambda l: len(where(last(l), 0)) == 4, 150); time.sleep(20); l = lines(f); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-1-set.png'); sim('terminate', udid, bid)
        if where(last(l), 0) != STAY: say(f'{plat} {name}: REMINDERS NOT SET, {last(l)!r}'); continue
        ask('/ctl/move'); time.sleep(3); f = launch(f'{name}-look', base, '-uiTestRefresh', '75')
        l = wait(f, lambda l: 'REFRESH' in l, 150); i = l.index('REFRESH') if 'REFRESH' in l else len(l); opened = last(l[:i]); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-2-opened-again.png')
        l = wait(f, lambda l: 'REFRESHED' in l and l[-1].startswith('reminders') and len(l) - l.index('REFRESHED') > 6, 150); end = last(l) if 'REFRESHED' in l else ''; sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-3-refreshed.png')
        say(f'{plat} {name}: opened again: {opened}'); say(f'{plat} {name}: after a refresh: {end}'); got[build].append((where(opened, 0), where(end, 0), where(opened, 1), where(end, 1)))
        sim('terminate', udid, bid); time.sleep(2)
for b, v in got.items():
    for c, w in WHAT.items(): say(f'{plat} {b}, {w}: reminder at the right time {sum(a.get(c) == NEW[c] for a, *_ in v)} of {len(v)} times when opened again, {sum(e.get(c) == NEW[c] for _, e, *_ in v)} of {len(v)} after a refresh')
ok = all(len(v) == rounds for v in got.values()) and all(e == STAY for _, e, *_ in got['parent']) and all(e == NEW for _, e, *_ in got['fix'])
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
