"""FORK-ONLY. Issue 249 on Apple TV: where one press of Up or Down on the remote goes on a show's page.
show_rows.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round starts with a new install of each build. The app is started again for every press. The remote is Xcode's own (XCUIRemote)."""
import copy, glob, os, plistlib, re, subprocess, sys, time

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']; CASES = 12
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-rows.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'rows-' not in f]; assert len(runs) == 1, runs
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
        plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(ROWS_OUT=os.path.abspath(out), ROWS_NAME=name)
        f = os.path.join(os.path.dirname(runs[0]), f'rows-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); t0 = time.time()
        try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/ShowRows/testRows'], capture_output=True, text=True, timeout=1500); tail = p.stdout[-3000:] + p.stderr[-1500:]
        except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-3000:])
        log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
        if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
        for l in text.splitlines():
            if not l.startswith('DONE'): say(f'{plat} {name}: {l}')
        got[build].append([(int(m[1]), m[2], m[3], m[4]) for m in re.finditer(r'PRESS season (\d) shown; (Up|Down) from \[(.*?)\] goes to \[(.*?)\]', text)])
        say(f'   {name} took {time.time() - t0:.0f} s')
right = lambda c: re.match(rf'Season {c[0]}\b', c[3]) is not None
for build, v in got.items():
    for shown in (1, 3):
        for way in ('Down', 'Up'):
            x = [c for rows in v for c in rows if c[0] == shown and c[1] == way]
            say(f'{plat} {build}, season {shown} being shown, {way}: reached it {sum(map(right, x))} of {len(x)} times')
full = lambda v: len(v) == rounds and all(len(x) == CASES for x in v); every = lambda b: [right(c) for x in got[b] for c in x]
ok = full(got['parent']) and full(got['fix']) and all(every('fix')) and not all(every('parent'))
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
