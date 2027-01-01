"""FORK-ONLY. Possible bug 38: a catch-up program on Apple TV, skipped to a place the archive does not have, or played on to it.
catchup_skip.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>. Before: the parent. After: the fix. The steps are in UITest.swift, the archive in skip_server.py."""
import copy, glob, json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-skip.txt', 'a')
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
def once(name, app, part, later):
    plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
    for t in ts:
        old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
        t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
        for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(PICK_OUT=out, PICK_NAME=name, PICK_PART=part)
    f = os.path.join(os.path.dirname(runs[0]), f'pick-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb'))
    fresh(); sim('uninstall', udid, bid); sim('install', udid, app); ask('/ctl/reset'); ask(f'/ctl/later?how={later}')
    try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Start/testStart'], capture_output=True, text=True, timeout=840); tail = p.stdout[-2500:] + p.stderr[-1000:]
    except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
    asked = ask('/ctl/log'); log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''
    for l in text.splitlines(): say(f'{plat} {name}: {l}')
    if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail); why(name)
    say(f'{plat} {name}: what the server saw (seconds from the start of the program that is on)')
    for e in asked: say('  ' + ' '.join(f'{k}={v}' for k, v in e.items()))
    return text, asked, 'DONE' in text or 'screenshot' not in tail and 'took too long' not in tail
def walk(name, app, part, later):
    text, asked, alive = once(name, app, part, later)
    if not alive and time.time() - T0 < 3000: say(f'{plat} {name}: the simulator stopped, once more'); text, asked, alive = once(name + '-again', app, part, later)
    return text, asked
# Run 53168422500 did round 1 of everything in its two hours, with 502 and good. This is round 2 of the rest.
CASES = [('skip', '404', rounds), ('skip', 'empty', rounds), ('nextpart', '404', rounds)]
good = {}
for r in range(2, rounds + 1):
    for part, later, times in CASES:
        if r > times: continue
        for build, app in (('parent', before), ('fix', after)):
            if later == 'good' and build == 'parent': continue
            name = f'{build}{r}-{part}-{later}'; text, seen = walk(name, app, part, later)
            last = next((l for l in reversed(text.splitlines()) if 'SCREEN 5' in l), '')
            hit = any(e['what'] in ('says 404', 'says 502', 'sends nothing') for e in seen) if later != 'good' else any(e['what'] == 'sent' and e['of'] >= 30 for e in seen)
            state = 'does not count' if not last or not hit else 'waits for ever' if 'Loading...' in last or 'Reconnecting' in last or 'Preparing' in last else 'plays or says so'
            good.setdefault((build, part, later), []).append(state)
            say(f'{plat} {name}: {state}; most connections at once {max([e.get("open_connections", 0) for e in seen] or [0])}; at the end the screen has: {last}')
for (build, part, later), v in sorted(good.items()): say(f'{plat} {build}, {part}, then {later}: ' + ', '.join(f'{v.count(x)} {x}' for x in dict.fromkeys(v)))
ok = all(x == 'plays or says so' for k, v in good.items() if k[0] == 'fix' for x in v); say('AS EXPECTED' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
