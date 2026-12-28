"""FORK-ONLY. Issue 242 on Apple TV: is a playlist that did not change downloaded again each time the app comes back?
m3u_resume.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round: a new install of each build, one start, three times away and back with the same list, a fourth time with a changed one."""
import copy, glob, json, os, plistlib, re, subprocess, sys, time, urllib.request

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-m3u.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'm3u-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb'))
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)

got = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True)
        if os.path.exists(f'{out}/changed'): os.remove(f'{out}/changed')
        plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(ROWS_OUT=os.path.abspath(out), ROWS_NAME=name)
        f = os.path.join(os.path.dirname(runs[0]), f'm3u-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); t0 = time.time()
        try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Resume/testResume'], capture_output=True, text=True, timeout=1500); tail = p.stdout[-3000:] + p.stderr[-1500:]
        except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-3000:])
        log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
        if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
        for l in text.splitlines():
            if not l.startswith('DONE'): say(f'{plat} {name}: {l}')
        asked = json.loads(urllib.request.urlopen('http://127.0.0.1:8099/ctl/log').read())
        steps = [(float(l.split()[0]), ' '.join(l.split()[1:])) for l in text.splitlines()]; row = {}
        f = f'{out}/{plat}-{name}-marks.txt'; marks = [l.split(' ', 2) for l in open(f).read().splitlines()] if os.path.exists(f) else []
        for (t, what), (end, _) in zip(steps, steps[1:]):
            row[what] = [(c, b) for u, c, b in asked if t <= u < end]; seen = [m[1:] for m in marks if t <= float(m[0]) < end]
            say(f'   {what}: the server sent {row[what] or "nothing, it was not asked"}; list on screen {seen[-1:] or "not sorted again"}')
        got[build].append((row, marks[-1][1:] if marks else None))
        say(f'   {name} took {time.time() - t0:.0f} s')
same = lambda b: [sum(x for c, x in row.get(f'BACK {n}', []) if c == 200) for row, _ in got[b] for n in (1, 2, 3)]
asks = lambda b: all(row.get(f'BACK {n}') for row, _ in got[b] for n in (1, 2, 3, 4))
new = lambda b: [last == ['5000', 'New Channel 1'] for _, last in got[b]]
for b in got: say(f'{plat} {b}: the same list was downloaded again {sum(x > 0 for x in same(b))} of {len(same(b))} times, {sum(same(b))} bytes; the changed list was shown {sum(new(b))} of {len(new(b))} times')
ok = asks('parent') and asks('fix') and all(x > 0 for x in same('parent')) and not any(same('fix')) and all(new('parent')) and all(new('fix'))
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
