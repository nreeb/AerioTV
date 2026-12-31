"""FORK-ONLY. Issue 281 on Apple TV: where does a group go that was never there before, in Manual order?
group_similar.py tvOS <simulator id> <parent.app> <fix.app> <out dir> <rounds>
Each round is a new install of each build and three starts: (1) the new group is not there yet, Music is moved up one place, which saves the order;
(2) the new group is there; with the change, the option is then turned on, off and on again with the remote; (3) a restart. The remote is Xcode's own (XCUIRemote)."""
import copy, glob, os, plistlib, re, subprocess, sys, time, urllib.parse, urllib.request

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-similar.txt', 'a')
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

ask = lambda p: urllib.request.urlopen('http://127.0.0.1:8099' + p, timeout=20).read().decode()
def step(name, app, n, option):
    plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
    for t in ts:
        old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
        t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
        for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(ROWS_OUT=os.path.abspath(out), ROWS_NAME=name, ROWS_STEP=str(n), ROWS_OPTION='1' if option else '0')
    f = os.path.join(os.path.dirname(runs[0]), f'keep-{name}-{n}.xctestrun'); plistlib.dump(plan, open(f, 'wb'))
    try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/GroupSimilar/testStep'], capture_output=True, text=True, timeout=900); tail = p.stdout[-3000:] + p.stderr[-1500:]
    except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-3000:])
    log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
    if f'DONE {n}' not in text: say(f'{plat} {name} step {n}: NOT FINISHED'); say(tail)
    got = {m[1]: m[2].split('; ') for m in re.finditer(rf'^ROWS {n} (before|after|on|off|on again): (.*)$', text, re.M)}
    marks = f'{out}/{plat}-{name}-marks.txt'; guide = open(marks).read().splitlines()[-1:] if os.path.exists(marks) else []
    saved = stored()
    say(f'{plat} {name} step {n}: rows {got}; first channels of the guide {guide}; saved order {re.sub(chr(10) + " *", " ", saved).strip()}; playlist read as {ask("/ctl/log")}'); return got
def stored():
    d = subprocess.run(['xcrun', 'simctl', 'get_app_container', udid, bid, 'data'], capture_output=True, text=True).stdout.strip()
    try: x = plistlib.load(open(f'{d}/Library/Preferences/{bid}.plist', 'rb')); return f"{x.get('channelGroupOrder')}, option {x.get('channelGroupOrder.newBesideSimilar')}"
    except Exception as e: return f'not read ({e})'
def where(l, new, similar):
    if new not in l: return 'missing'
    i = l.index(new); return 'behind ' + similar if i and l[i - 1] == similar else 'the bottom' if i == len(l) - 1 else 'somewhere else'
ok = True
for r in range(1, rounds + 1):
    new, similar = (('Hockey | AHL', 'Hockey | NHL'), ('Hockey | NHL', 'Hockey | AHL'))[(r - 1) % 2]
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True); fix = build == 'fix'
        ask('/ctl/away?g=' + urllib.parse.quote(new)); a = step(name, app, 1, fix).get('after', []); ask('/ctl/away'); b = step(name, app, 2, fix); c = step(name, app, 3, fix)
        got = [where(l, new, similar) for l in (b.get('before', []), *((b.get(k, []) for k in ('on', 'off', 'on again')) if fix else ()), c.get('before', []))]
        want = ['the bottom', 'behind ' + similar, 'the bottom', 'behind ' + similar, 'behind ' + similar] if fix else ['the bottom'] * 2
        good = bool(a) and new not in a and got == want; ok &= good
        say(f'{plat} {name}: new group {new}; ' + ', '.join(f'{k}: {v}' for k, v in zip(('at first', 'option on', 'off', 'on again', 'after a restart') if fix else ('at first', 'after a restart'), got)) + ('' if good else '  NOT AS EXPECTED'))
say('the option works, the parent has none' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
