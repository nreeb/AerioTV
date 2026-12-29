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
T0 = time.time()
def fresh():
    """Every part starts on a simulator that was just started: in run 52586447331 it went black and stopped answering after ten minutes."""
    for a, limit in ((['shutdown', udid], 90), (['boot', udid], 90), (['bootstatus', udid, '-b'], 240)):
        try: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, timeout=limit)
        except subprocess.TimeoutExpired:
            say(f'{plat} simctl {a[0]} did not answer in {limit} s')
            if a[0] == 'shutdown': subprocess.run(['killall', '-9', 'com.apple.CoreSimulator.CoreSimulatorService'], capture_output=True)
def why(name):
    r = subprocess.run('uptime; ls -t ~/Library/Logs/DiagnosticReports | head -8', shell=True, capture_output=True, text=True).stdout
    say(f'{plat} {name}: the Mac says: {r}')
    try: l = subprocess.run(['xcrun', 'simctl', 'spawn', udid, 'log', 'show', '--last', '6m', '--style', 'compact', '--predicate', 'messageType == fault OR messageType == error OR process == "Aerio" AND subsystem BEGINSWITH "app.molinete"'], capture_output=True, text=True, timeout=120).stdout
    except subprocess.TimeoutExpired: l = 'the simulator did not answer'
    open(f'{out}/{plat}-{name}-system.txt', 'w').write(l[-60000:])
def once(name, app, part):
    plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
    for t in ts:
        old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
        t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
        for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(PICK_OUT=out, PICK_NAME=name, PICK_PART=part)
    f = os.path.join(os.path.dirname(runs[0]), f'pick-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb'))
    fresh(); sim('uninstall', udid, bid); sim('install', udid, app); ask('/ctl/reset')
    try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Start/testStart'], capture_output=True, text=True, timeout=840); tail = p.stdout[-2500:] + p.stderr[-1000:]
    except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
    asked = ask('/ctl/log'); log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
    for l in text.splitlines(): say(f'{plat} {name}: {l}')
    if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail); why(name)
    say(f'{plat} {name}: what the server saw (seconds from the start of the program that is on)')
    for e in asked: say('  ' + ' '.join(f'{k}={v}' for k, v in e.items()))
    return text, asked, 'DONE' in text or 'screenshot' not in tail and 'took too long' not in tail
def walk(name, app, part):
    text, asked, alive = once(name, app, part)
    if not alive and time.time() - T0 < 2400: say(f'{plat} {name}: the simulator stopped, once more'); text, asked, alive = once(name + '-again', app, part)
    return text, asked
ok = True
def judge(what, good): global ok; ok &= bool(good); say(f'{plat} {what}: {"yes" if good else "NO"}')
for r in range(1, rounds + 1):
    for build, app in (('fix', after), ('parent', before)):
        fix = build == 'fix'; every = []
        def asks(seen): every.extend(seen); return [e['at'] for e in seen if e['what'] == 'asks for']
        text, seen = walk(f'{build}{r}-past', app, 'past'); old = asks(seen)
        judge(f'{build}: watched in part: finished', 'DONE' in text)
        judge(f'{build}: the menu of the program watched in part {"has" if fix else "does not have"} Play from Beginning', any('MENU 4-before' in l and ('Play from Beginning' in l) == fix for l in text.splitlines()))
        judge(f'{build}: it came back {"at the start" if fix else "in the middle"}: asked for {old}', len(old) > 1 and (old[-1] == 0) == fix and (fix or old[-1] > 60))
        text, seen = walk(f'{build}{r}-now', app, 'now'); now = asks(seen)
        judge(f'{build}: the program that is on: finished', 'DONE' in text)
        judge(f'{build}: the menu of the program that is on {"has" if fix else "does not have"} Watch from Start', any('MENU 6-on-now' in l and ('Watch from Start' in l) == fix for l in text.splitlines()))
        if fix:
            judge(f'{build}: opened at its start and went on with the next parts: asked for {now}', len(now) > 1 and now[0] == 0 and now == sorted(now))
            text, seen = walk(f'{build}{r}-stopped', app, 'stopped'); dead = asks(seen)
            judge(f'{build}: a stopped archive was asked again 3 times at most, then said so: asked for {dead}', dead and dead[0] == 0 and 2 <= len(dead) <= 4 and 'STATUS No more of this program' in text)
        else: judge(f'{build}: nothing of the program that is on was asked for: {now}', not now)
        judge(f'{build}: never two connections at once', all(e.get('open_connections', 1) == 1 for e in every))
say('AS EXPECTED' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
