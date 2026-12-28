"""FORK-ONLY. Ledger bug 27 on Apple TV: how often is the whole guide downloaded at a start?
guide_downloads.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round, for each build and each kind of list: a new install watched for 100 s, then the same app started again and watched for 60 s."""
import json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-guide.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
KINDS = {'same': 'ids agree', 'case': 'ids differ in case only', 'absent': 'ids not in the guide'}; got = {}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        for kind, what in KINDS.items():
            sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr
            for start, long in (('first', 100), ('second', 60)):
                name = f'{build}-round{r}-{kind}-{start}'; ask('/ctl/reset'); f = f'{out}/{plat}-{name}.log'; t0 = time.time()
                p = sim('launch', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestM3U', f'http://127.0.0.1:8099/{kind}/list.m3u', '-uiTestEPG', f'http://127.0.0.1:8099/{kind}/guide.xml',
                        '-whatsNew.permanentlyDisabled', 'YES', '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv'); assert p.returncode == 0, p.stderr
                time.sleep(long); l = ask('/ctl/log'); g = [e for e in l if e[1] == 'guide']; got.setdefault((build, kind, start), []).append((len(g), sum(e[1] == 'playlist' for e in l)))
                sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png'); sim('terminate', udid, bid); time.sleep(2)
                say(f'{plat} {name}, {what}: guide downloaded {len(g)} times ({sum(e[2] for e in g) / 1e6:.1f} MB), at ' + (', '.join(f'{e[0] - t0:.1f}' for e in g) or '-') + f' s; playlist {got[build, kind, start][-1][1]} times')
for (build, kind, start), v in got.items(): say(f'{plat} {build}, {KINDS[kind]}, {start} start: guide downloads {[a for a, _ in v]}')
n = lambda b, k: [a for a, _ in got[b, k, 'first']]
ok = all(all(v) for v in (n(b, k) for b in ('parent', 'fix') for k in KINDS)) and min(n('parent', 'absent')) >= 10 and max(n('fix', 'absent') + n('fix', 'case')) <= 4
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
