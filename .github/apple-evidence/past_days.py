"""FORK-ONLY. Bug 42 on Apple TV: are the past days of the guide still there after the app is started again?
past_days.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>. The server has 14 past days for every channel, half of the channels have 14 days of catch-up."""
import copy, glob, json, os, plistlib, sqlite3, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-history.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
def sim(*a): return subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True, timeout=300).stdout.strip()
ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
def count():
    """(past, to come, MB, days back, days ahead) or None."""
    root = sim('get_app_container', udid, bid, 'data'); now = time.time() - 978307200
    for f in glob.glob(f'{root}/**/*.store', recursive=True):
        try:
            db = sqlite3.connect(f'file:{f}?mode=ro', uri=True, timeout=10)
            n = db.execute('select coalesce(sum(ZENDTIME<?),0), coalesce(sum(ZENDTIME>=?),0), min(ZSTARTTIME), max(ZENDTIME) from ZEPGPROGRAM', (now, now)).fetchone(); db.close()
            if n[2] is None: return (0, 0, 0, 0, 0)
            return (n[0], n[1], sum(os.path.getsize(f + x) for x in ('', '-wal') if os.path.exists(f + x)) / 1e6, (now - n[2]) / 86400, (n[3] - now) / 86400)
        except sqlite3.Error as e: print('store:', e, flush=True)
    return None
show = lambda c: f'{c[0]} past programs ({c[3]:.1f} days back), {c[1]} to come ({c[4]:.1f} days ahead), {c[2]:.1f} MB' if c else 'NO STORE'
def start(name, longest=600):
    """Starts the app on Live TV, waits until the stored guide stands still, closes it. Gives the count and the past days it asked for."""
    ask('/ctl/reset'); f = f'{out}/{plat}-{name}.log'
    p = subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestDispatcharr', 'http://127.0.0.1:8099', '-whatsNew.permanentlyDisabled', 'YES',
        '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv'], capture_output=True, text=True, timeout=300); assert p.returncode == 0, p.stderr
    t0 = since = time.time(); last = None; most = 0
    while time.time() - t0 < longest:
        time.sleep(5); c = count(); asked = len(ask('/ctl/log')); most = max(most, c[0] if c else 0)
        if c and (c[0] // 200, c[1] // 200, asked) != last: last = (c[0] // 200, c[1] // 200, asked); since = time.time()
        if last and last[1] and time.time() - t0 > 100 and time.time() - since > 50: break
    sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png'); sim('terminate', udid, bid); time.sleep(3); c = count(); past = sorted(d for d in ask('/ctl/log') if d < 0)
    say(f'{plat} {name}: {show(c)}; asked for {len(past)} past days {sorted(set(past))}; most past programs while it ran {most}')
    return c, past
got = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    for build, app in (('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before)):
        n = f'{build}{r}'; sim('uninstall', udid, bid); sim('install', udid, app)
        a, first = start(f'{n}-1-first-start', 900); b, second = start(f'{n}-2-second-start', 900)
        got[build].append((a, len(set(first)), b, len([d for d in second if d < -3])))
for build, l in got.items():
    say(f'{plat} {build}: past days asked for at the first start {[x[1] for x in l]}, days of past stored after it {[round(x[0][3], 1) if x[0] else None for x in l]}; at the second start days older than 3 asked for {[x[3] for x in l]}, stored after it {[round(x[2][3], 1) if x[2] else None for x in l]}')
good = all(x[0] and x[2] and x[0][3] > 12 and x[2][3] > 12 for x in got['fix']); bad = all(x[0] and x[2] and x[0][3] < 4 and x[2][3] < 4 for x in got['parent'])
say('fault on the parent, gone with the fix' if good and bad else 'NOT AS EXPECTED'); sys.exit(not (good and bad))
