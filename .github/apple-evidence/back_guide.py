"""FORK-ONLY. Issue 282 on Apple TV: does Back from a channel to the guide get slower once Movies, TV Shows and Settings have been opened?
back_guide.py tvOS <simulator id> <parent.app> <out dir> <rounds>. Only the parent's code. Each round starts the app twice, once with the tabs opened first."""
import threading, copy, glob, os, plistlib, re, statistics, subprocess, sys, time, urllib.request
plat, udid, app, out, rounds = *sys.argv[1:5], int(sys.argv[5]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{app}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-back.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'pick-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb'))
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)
def fresh():
    for a, limit in ((['shutdown', udid], 90), (['boot', udid], 90), (['bootstatus', udid, '-b'], 240)):
        try: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, timeout=limit)
        except subprocess.TimeoutExpired: say(f'{plat} simctl {a[0]} did not answer in {limit} s')
parts = ['tabs']; got = {p: [] for p in parts}; starts = {p: [] for p in parts}
for r in range(1, rounds + 1):
    for part in parts if r % 2 else parts[::-1]:
        name = f'{part}-round{r}'; plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(PICK_OUT=out, PICK_NAME=name, PICK_PART=f'tabs{(r + 1) % 2}')
        f = os.path.join(os.path.dirname(runs[0]), f'pick-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); t0 = time.time()
        fresh(); subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True, timeout=120)
        def look():
            log = f'{out}/{plat}-{name}.log'
            while not over.is_set():
                if os.path.exists(log) and 'LOOK' in open(log).read():
                    pid = subprocess.run(['pgrep', '-n', '-f', 'Aerio.app/Aerio'], capture_output=True, text=True).stdout.strip()
                    s = subprocess.run(['sample', pid, '6', '-mayDie', '-file', f'{out}/{plat}-{name}-sample.txt'], capture_output=True, text=True); say(f'   {name}: looked at {pid}, {s.returncode} {s.stderr[-200:]}'); return
                over.wait(.3)
        over = threading.Event(); eye = threading.Thread(target=look); eye.start()
        try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/BackGuide/testBack'], capture_output=True, text=True, timeout=1500); tail = p.stdout[-2500:] + p.stderr[-1000:]
        except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
        over.set(); eye.join()
        read = lambda f: open(f).read() if os.path.exists(f) else ''
        text, marks = read(f'{out}/{plat}-{name}.log'), read(f'{out}/{plat}-{name}-marks.txt')
        for l in (text + marks).splitlines(): say(f'{plat} {name}: {l}')
        if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
        new = [(int(a), int(b), int(c)) for a, b, c, d in re.findall(r'BACK guide after (\d+) ms, player left after (-?\d+) ms, longest without a frame (\d+) ms, on the channel: (\w+), library loading: no', marks) if d == 'yes']
        if part == 'none0' or marks.count('TAB ') >= 2: got[part] += new; starts[part].append([u[0] for u in new])
        say(f'   {name}: {marks.count("library loading: yes")} presses left out because the library was loading')
        say(f'   {name} took {time.time() - t0:.0f} s; the server was asked, in all, for ' + urllib.request.urlopen('http://127.0.0.1:8099/ctl/log').read().decode())
rows = []
for r in range(1, rounds + 1):
    f = f'{out}/{plat}-tabs-round{r}-marks.txt'; L = open(f).read().splitlines() if os.path.exists(f) else []; seen = 0
    for a, b in zip(L, L[1:]):
        m = re.match(r'BACK guide after (\d+) ms, player left after (-?\d+) ms, longest without a frame (\d+) ms, on the channel: (\w+), library loading: (\w+)', a)
        if not m or not b.startswith('BUILT'): continue
        seen += 1; v = dict(re.findall(r'(\S+)=(\d+)', b))
        # The first press of a start is always slower: left out.
        if seen > 1 and m[4] == 'yes' and m[5] == 'no': rows.append((r, int(v['mode']), int(m[1]), int(re.search(r'missed (\d+)', b)[1]), int(v['worked']), int(v['workedAll']), int(v.get('MoviesView', 0)) + int(v.get('SettingsView', 0))))
med = lambda x: round(statistics.median(x)) if x else None
for k, what in ((2, 'from the press until the guide has the focus, ms'), (3, 'frames missed, ms'), (4, 'work of the main thread until then, ms'), (5, 'work until a second later, ms'), (6, 'Movies and Settings built again, times')):
    for mode, name in ((0, 'as today'), (1, 'hidden tabs left alone')):
        t = sorted(x[k] for x in rows if x[1] == mode); say(f'{plat} {what}: {name}: {len(t)} times, middle {med(t)}, {t[:1]} to {t[-1:]}; by start {[med([x[k] for x in rows if x[1] == mode and x[0] == r]) for r in range(1, rounds + 1)]}')
n = [sum(x[1] == m for x in rows) for m in (0, 1)]; ok = min(n) >= rounds * 9; say('MEASURED' if ok else f'NOT ENOUGH MEASURED {n}'); sys.exit(not ok)
