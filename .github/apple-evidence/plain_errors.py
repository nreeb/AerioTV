"""FORK-ONLY. Issue 267 on Apple TV: what does the app say when a playlist cannot be loaded, and does it name the server?
plain_errors.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>"""
import os, plistlib, re, subprocess, sys, time
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-errors.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
U = 'http://127.0.0.1:8099/'
CASES = [('no such server', 'http://tv.example.invalid:9191/list.m3u'), ('server is off', 'http://127.0.0.1:8098/list.m3u'), ('answers too late', U + 'late.m3u'),
         ('error 403', U + '403.m3u'), ('error 404', U + '404.m3u'), ('error 500', U + '500.m3u'), ('error 503', U + '503.m3u')]
got = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        for what, url in CASES:
            sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr
            name = f'{build}-round{r}-{what.replace(" ", "-")}'; f = f'{out}/{plat}-{name}.log'
            p = sim('launch', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestM3U', url, '-uiTestErrors', 'YES', '-whatsNew.permanentlyDisabled', 'YES',
                    '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv'); assert p.returncode == 0, p.stderr
            t0 = time.time(); line = None
            while time.time() - t0 < 75 and not line:
                time.sleep(1); line = next((m[1] for m in re.finditer(r'\[ERRORS\] END (.+)', open(f, errors='replace').read())), None)
            time.sleep(3); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png'); sim('terminate', udid, bid); time.sleep(1)
            names = bool(line and re.search(r'127\.0\.0\.1|example', line)); got[build].append((line, names))
            say(f'{plat} {name}: ' + (f'"{line}"' + (', NAMES THE SERVER' if names else '') if line else 'NO LINE'))
for b, l in got.items(): say(f'{plat} {b}: {sum(n for _, n in l)} of {len(l)} lines name the server; no line {sum(not x for x, _ in l)} times')
ok = all(x for l in got.values() for x, _ in l) and any(n for _, n in got['parent']) and not any(n or 'Something went wrong' in x for x, n in got['fix'])
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
