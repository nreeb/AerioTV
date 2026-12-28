"""FORK-ONLY. Issues 270 and 273 on Apple TV: does a group that is being moved in Manage Groups stay in view, and what does All Channels start with?
group_move.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round: a new install of each build, 12 presses of Down with one group and 12 of Up with another. The remote is Xcode's own (XCUIRemote)."""
import copy, glob, os, plistlib, re, subprocess, sys, time

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-move.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'move-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb'))
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)

got = {'parent': [], 'fix': []}; order = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True)
        plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(ROWS_OUT=os.path.abspath(out), ROWS_NAME=name)
        f = os.path.join(os.path.dirname(runs[0]), f'move-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); t0 = time.time()
        try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/GroupMove/testMove'], capture_output=True, text=True, timeout=1500); tail = p.stdout[-3000:] + p.stderr[-1500:]
        except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-3000:])
        log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
        if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
        for l in text.splitlines():
            if not l.startswith('DONE'): say(f'{plat} {name}: {l}')
        got[build].append([(m[1], m[2] == 'in view') for m in re.finditer(r'MOVE (Up|Down) \d+: .*, (in view|OUT OF VIEW)', text)])
        f = f'{out}/{plat}-{name}-marks.txt'; m = open(f).read().splitlines() if os.path.exists(f) else []
        order[build].append(m[-1] if m else ''); say(f'   first channels: at the start {m[:1]}, at the end {m[-1:]}')
        say(f'   {name} took {time.time() - t0:.0f} s')
for build, v in got.items():
    for way in ('Down', 'Up'):
        x = [seen for moves in v for w, seen in moves if w == way]
        say(f'{plat} {build}, {way}: the group was out of view after {x.count(False)} of {len(x)} presses')
    say(f'{plat} {build}: All Channels starts with Channel 01 in {sum(o.startswith("Channel 01") for o in order[build])} of {len(order[build])} rounds')
full = all(len(v) == rounds and all(len(m) == 24 for m in v) for v in got.values()); out_of = lambda b: sum(not seen for m in got[b] for _, seen in m)
ok = full and out_of('parent') > 0 and out_of('fix') == 0
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
