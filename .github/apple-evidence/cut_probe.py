"""FORK-ONLY. Issues 271 and 277 on Apple TV, parent code only: what happens after a cut-off when the next connection is silent, and with a picture that
cannot be decoded? cut_probe.py tvOS <simulator id> <app> <the same app> <out dir> <rounds>"""
import json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, app, _, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{app}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-probe.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr; complete = True
WHAT = {4: ('whole', 45), 5: ('cut, the next is good', 70), 1: ('cut, the next is silent', 160), 2: ('quiet, the next is silent', 160), 3: ('damaged picture', 150)}
for r in range(1, rounds + 1):
    for n in (4, 5, 1, 2, 3) if r == 1 else (1, 2, 3):
        what, long = WHAT[n]; name = f'round{r}-channel{n}'; ask('/ctl/reset'); f = f'{out}/{plat}-{name}.log'
        p = sim('launch', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestM3U', 'http://127.0.0.1:8099/list.m3u', '-whatsNew.permanentlyDisabled', 'YES',
                '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-uiTestWalk', str(n)); assert p.returncode == 0, p.stderr
        t0 = time.time(); start = None
        while time.time() - t0 < 100 and not start: time.sleep(0.5); start = next((e[0] for e in ask('/ctl/log') if e[1] == 'sends'), None)
        if not start: complete = False; say(f'{plat} {name}, {what}: NOT OPENED'); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-not-opened.png'); continue
        for at in range(10, long + 1, 10):
            time.sleep(max(0, start + at - time.time())); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-{at:03d}s.png')
        say(f'{plat} {name}, {what}, seconds from its first video: ' + ', '.join(f'{e[0] - start:.1f} {e[1]} (connection {e[3]})' for e in ask('/ctl/log')))
        sim('terminate', udid, bid); time.sleep(3)
say('measured' if complete else 'NOT COMPLETE'); sys.exit(not complete)
