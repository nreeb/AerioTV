"""FORK-ONLY. Issue 280 on Apple TV: does a group in Manual order keep its place while it has no channels?
group_keep.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round is a new install of each build and three starts: (1) all groups there, Music is moved up one place; (2) one group has no channels,
Music is moved up one place; (3) the group is back, nothing is moved. A different group each round. The remote is Xcode's own (XCUIRemote)."""
import copy, glob, os, plistlib, re, subprocess, sys, time, urllib.parse, urllib.request

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-keep.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'keep-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb'))
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)

AWAY = ['Hockey | AHL', 'News', 'Hockey | NHL']
ask = lambda p: urllib.request.urlopen('http://127.0.0.1:8099' + p, timeout=20).read().decode()
def step(name, app, n):
    plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
    for t in ts:
        old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
        t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
        for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(ROWS_OUT=os.path.abspath(out), ROWS_NAME=name, ROWS_STEP=str(n))
    f = os.path.join(os.path.dirname(runs[0]), f'keep-{name}-{n}.xctestrun'); plistlib.dump(plan, open(f, 'wb'))
    try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/GroupKeep/testStep'], capture_output=True, text=True, timeout=900); tail = p.stdout[-3000:] + p.stderr[-1500:]
    except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-3000:])
    log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
    if f'DONE {n}' not in text: say(f'{plat} {name} step {n}: NOT FINISHED'); say(tail)
    got = {m[1]: m[2].split('; ') for m in re.finditer(rf'^ROWS {n} (before|after): (.*)$', text, re.M)}
    saved = subprocess.run(['xcrun', 'simctl', 'spawn', udid, 'defaults', 'read', bid, 'channelGroupOrder'], capture_output=True, text=True).stdout
    say(f'{plat} {name} step {n}: rows {got}; saved order {re.sub(chr(10) + " *", " ", saved).strip()}; playlist read as {ask("/ctl/log")}'); return got
kept = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    away = AWAY[(r - 1) % 3]
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True)
        ask('/ctl/away'); a = step(name, app, 1).get('after', []); ask('/ctl/away?g=' + urllib.parse.quote(away)); b = step(name, app, 2); ask('/ctl/away'); c = step(name, app, 3).get('before', [])
        gone = away in a and b.get('after') and away not in b['after']
        front = lambda l: l[l.index(away) - 1] if away in l and l.index(away) else 'nothing'
        where = 'not tested' if not (gone and away in c) else 'its place' if front(c) == front(a) and c[-1] != away else 'the bottom' if c[-1] == away else 'somewhere else'
        kept[build].append(where); say(f'{plat} {name}: {away} was behind {front(a)}, left the list, came back at {where}: {c}')
for build, l in kept.items(): say(f'{plat} {build}: {l}')
ok = all(x == 'the bottom' for x in kept['parent']) and all(x == 'its place' for x in kept['fix']) and all(len(l) == rounds for l in kept.values())
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
