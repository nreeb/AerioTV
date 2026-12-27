"""FORK-ONLY. Issue 255 on Apple TV: how long after the player's controls show or hide does the remote's focus move?
focus_wait.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round: a new install of each build, one start, ten openings with Select, each hiding by itself."""
import copy, glob, os, plistlib, statistics, subprocess, sys, time, urllib.request

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-focus.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'focus-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb'))
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)

got = {b: {'SHOW': [], 'HIDE': []} for b in ('parent', 'fix')}; row = {'parent': 0, 'fix': 0}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True)
        plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(ROWS_OUT=os.path.abspath(out), ROWS_NAME=name)
        f = os.path.join(os.path.dirname(runs[0]), f'focus-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); t0 = time.time()
        try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/FocusWait/testFocusWait'], capture_output=True, text=True, timeout=900); tail = p.stdout[-3000:] + p.stderr[-1500:]
        except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-3000:])
        log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
        if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
        for l in text.splitlines(): say(f'{plat} {name}: {l}')
        f = f'{out}/{plat}-{name}-marks.txt'; marks = [(float(a), b) for a, b in (l.split(' ', 1) for l in open(f).read().splitlines())] if os.path.exists(f) else []
        # From the first time the controls hid by themselves: what comes before is the opening of the channel, told apart below.
        start = next((k for k, m in enumerate(marks) if m[1] == 'HIDE' and any(x[1] == 'SHOW' for x in marks[:k])), len(marks))
        say(f'   while the channel opened: {[(round(t - marks[0][0]), x) for t, x in marks[:start + 1]][:30]}')
        for k in range(start + 1, len(marks)):
            t, x = marks[k]
            if x not in ('SHOW', 'HIDE'): continue
            after = []
            for u, y in marks[k + 1:]:
                if y in ('SHOW', 'HIDE'): break
                after.append((round(u - t, 1), y))
            row[build] += any(y == 'ROW-MOVED-FOCUS' for _, y in after)
            moved = next((u for u, y in after if y.startswith('MOVED')), None); got[build][x].append(moved)
            say(f'   {x}: focus moved after {moved} ms; all {after[:6]}')
        say(f'   {name} took {time.time() - t0:.0f} s; the server was asked, in all, for ' + urllib.request.urlopen('http://127.0.0.1:8099/ctl/log').read().decode())
for build, v in got.items():
    for x, times in v.items():
        t = sorted(u for u in times if u is not None)
        say(f'{plat} {build}, controls {x}: {len(times)} times, focus moved in {len(t)}; ' + (f'middle {statistics.median(t):.1f} ms, lowest {t[0]}, highest {t[-1]}' if t else 'no times'))
    say(f'{plat} {build}: the code with the 0.1 s wait moved the focus {row[build]} times in these openings')
ok = all(len([u for u in got[b]['SHOW'] if u is not None]) >= rounds * 8 for b in got); say('measured' if ok else 'NOT ENOUGH MEASURED'); sys.exit(not ok)
