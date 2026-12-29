"""FORK-ONLY. Issues 274 (Play from Beginning) and 275 (Watch from Start) on Apple TV.
catchup_start.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>. Before: the parent. After: both changes. The steps are in UITest.swift, the archive in start_server.py."""
import copy, glob, json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-start.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
def sim(*a): return subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True, timeout=300).stdout.strip()
ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'pick-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb'))
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)
def walk(name, app):
    plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
    for t in ts:
        old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
        t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
        for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(PICK_OUT=out, PICK_NAME=name)
    f = os.path.join(os.path.dirname(runs[0]), f'pick-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb'))
    sim('uninstall', udid, bid); sim('install', udid, app); ask('/ctl/reset')
    try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Start/testStart'], capture_output=True, text=True, timeout=1800); tail = p.stdout[-2500:] + p.stderr[-1000:]
    except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
    log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
    for l in text.splitlines(): say(f'{plat} {name}: {l}')
    if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
    sim('terminate', udid, bid); time.sleep(2); asked = ask('/ctl/log')
    say(f'{plat} {name}: what the server saw (seconds from the start of the program that is on)')
    for e in asked: say('  ' + ' '.join(f'{k}={v}' for k, v in e.items()))
    return text, asked
ok = True
def judge(what, good): global ok; ok &= bool(good); say(f'{plat} {what}: {"yes" if good else "NO"}')
for r in range(1, rounds + 1):
    for build, app in (('fix', after), ('parent', before)):
        text, seen = walk(f'{build}{r}', app); fix = build == 'fix'; asks = [e for e in seen if e['what'] == 'asks for']
        old = [e['at'] for e in asks if e['program'] == 'before']; now = [e['at'] for e in asks if e['program'] == 'on now' and e['channel'] == 2]; dead = [e['at'] for e in asks if e['channel'] == 3]
        judge(f'{build}: finished', 'DONE' in text)
        judge(f'{build}: the menu of the program watched in part {"has" if fix else "does not have"} Play from Beginning', any('MENU 4-before' in l and ('Play from Beginning' in l) == fix for l in text.splitlines()))
        judge(f'{build}: it came back {"at the start" if fix else "in the middle"}: asked for {old}', old and (old[-1] == 0) == fix and (fix or old[-1] > 60))
        judge(f'{build}: the menu of the program that is on {"has" if fix else "does not have"} Watch from Start', any('MENU 6-on-now' in l and ('Watch from Start' in l) == fix for l in text.splitlines()))
        if fix:
            judge(f'{build}: opened at its start and went on with the next parts: asked for {now}', now and now[0] == 0 and len(now) > 1)
            judge(f'{build}: a stopped archive was asked again 3 times at most, then said so: asked for {dead}', dead and dead[0] == 0 and 2 <= len(dead) <= 4 and 'STATUS No more of this program' in text)
        else: judge(f'{build}: nothing of the program that is on was asked for: {now}', not now)
        judge(f'{build}: never two connections at once', all(e.get('open_connections', 1) == 1 for e in seen))
say('AS EXPECTED' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
