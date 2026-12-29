"""FORK-ONLY. Issue 269 on Apple: pictures of where the app says how to record, on both builds.
record_hints.py <iOS|tvOS> <simulator id> <before.app> <after.app> <out dir> <rounds>. Playlists: a made-up M3U (8099) and a made-up Dispatcharr whose account may record (8098)."""
import json, os, plistlib, subprocess, sys, time, urllib.request
here = os.path.dirname(os.path.abspath(__file__)); plat, udid, before, after, out, _ = sys.argv[1:7]; out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-hints.txt', 'a'); bad = 0
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True, timeout=600)
subprocess.Popen([sys.executable, '-u', f'{here}/fake_dispatcharr.py', '8098', '12'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)
LIST = {'m3u': ['-uiTestM3U', 'http://127.0.0.1:8099/list.m3u'], 'server': ['-uiTestDispatcharr', 'http://127.0.0.1:8098']}
def look(name, playlist, shots, *more):
    global bad
    f = f'{out}/{plat}-{name}'; p = sim('launch', '--terminate-running-process', f'--stdout={f}.log', f'--stderr={f}.log', udid, bid, *LIST[playlist], '-whatsNew.permanentlyDisabled', 'YES', '-dsyncUpgradeOfferDeclined', 'YES',
        '-hasCompletedOnboarding', 'YES', '-defaultLiveTVView', 'guide', *more)
    if p.returncode: say(f'{plat} {name}: NOT STARTED {p.stderr}'); bad += 1; return
    t0 = time.time()
    if '-uiTestWalk' in more:
        while time.time() - t0 < 120 and not any(x[1] == 'sends' for x in json.loads(urllib.request.urlopen('http://127.0.0.1:8099/ctl/log').read())): time.sleep(0.5)
        t0 = time.time()
    for s in shots:
        time.sleep(max(0, t0 + s - time.time())); sim('io', udid, 'screenshot', f'{f}-{s}s.png')
    alive = f'UIKitApplication:{bid}' in sim('spawn', udid, 'launchctl', 'list').stdout
    say(f'{plat} {name}: {len(shots)} pictures, app {"running" if alive else "NOT RUNNING"}'); bad += not alive
    sim('terminate', udid, bid); time.sleep(2)
for build, app in (('parent', before), ('new', after)):
    for pl in LIST:
        sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr
        look(f'{build}-{pl}-guide', pl, (45,), '-defaultTab', 'livetv')
        look(f'{build}-{pl}-guide-again', pl, (30,), '-defaultTab', 'livetv')
        look(f'{build}-{pl}-dvr', pl, (30,), '-defaultTab', 'dvr', '-uiTestDVR', 'YES')
        if plat == 'iOS' and build == 'new': look(f'{build}-{pl}-list', pl, (30,), '-defaultTab', 'livetv', '-uiTestHelp', 'YES')
        if plat == 'iOS' and pl == 'm3u':
            urllib.request.urlopen('http://127.0.0.1:8099/ctl/reset'); look(f'{build}-{pl}-player', pl, (2, 4, 6, 10), '-defaultTab', 'livetv', '-uiTestWalk', '4')
say('the pictures have to be looked at'); sys.exit(bad > 0)
