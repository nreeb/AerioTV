"""FORK-ONLY. Ledger bug 18 on Apple TV: is the old channel's stream switched on the server after the viewer went to another channel?
stream_walk.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round, for each build: a new install, then channel 1 (silent) is opened twice: once the viewer stays, once they go to channel 2 while the app reads the status."""
import json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-walk.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
got = {b: {'stay': [], 'change': []} for b in ('parent', 'fix')}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        sim('uninstall', udid, bid); p = sim('install', udid, app); assert p.returncode == 0, p.stderr
        for mode in ('stay', 'change'):
            name = f'{build}-round{r}-{mode}'; ask('/ctl/reset'); f = f'{out}/{plat}-{name}.log'
            p = sim('launch', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestDispatcharr', 'http://127.0.0.1:8099', '-whatsNew.permanentlyDisabled', 'YES',
                    '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-uiTestWalk', mode); assert p.returncode == 0, p.stderr
            t0 = time.time(); asked = None
            while time.time() - t0 < 180:
                time.sleep(1); now = ask('/ctl/log'); opened = next((t for t, w, i in now if w == 'open' and i == 1), None)
                asked = asked or next((t for t, w, i in now if w == 'status' and i == 1 and opened and t - opened > 25), None)
                if asked and time.time() - asked > 14: break
            log = ask('/ctl/log'); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png'); sim('terminate', udid, bid); time.sleep(3)
            start = next((t for t, w, i in log if w == 'open' and i == 1), t0)
            say(f'{plat} {name}: ' + (', '.join(f'{t - start:.1f} s {w} channel {i}' for t, w, i in log) or 'nothing asked'))
            t2 = next((t for t, w, i in log if w == 'open' and i == 2), None); c1 = [t for t, w, i in log if w == 'change_stream' and i == 1]
            got[build][mode].append({'read': asked is not None, 'moved': t2 is not None, 'switched': bool(c1), 'late': t2 is not None and any(t > t2 for t in c1), 'plays': any(w == 'sends' and i == (1 if mode == 'stay' else 2) for t, w, i in log)})
n = lambda b, m, k: sum(x[k] for x in got[b][m])
for b in got:
    say(f'{plat} {b}, the viewer stays on channel 1: its stream was switched {n(b, "stay", "switched")} of {rounds} times')
    say(f'{plat} {b}, the viewer goes to channel 2 during the status read: got there {n(b, "change", "moved")} of {rounds} times; the stream of channel 1 was still switched {n(b, "change", "switched")} times, {n(b, "change", "late")} of them after channel 2 was opened')
ok = all(n(b, 'stay', 'switched') == n(b, 'change', 'moved') == rounds for b in got) and n('parent', 'change', 'switched') > 0 and n('fix', 'change', 'switched') == 0
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
