"""FORK-ONLY. Issue 252 on Apple: counts the made-up programs the app stores, from its own database on the simulator.
guide_filler.py <iOS|tvOS> <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round: the parent's code on a new install, the fix installed over that, then the fix on a new install."""
import glob, os, plistlib, sqlite3, subprocess, sys, time

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-numbers.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
def sim(*a, check=True): return subprocess.run(['xcrun', 'simctl', *a], check=check, capture_output=True, text=True, timeout=300).stdout.strip()

def count():
    """(all programs, made-up ones, MB) from the store, or None while there is none. Made-up: 4 hours long, titled "Channel <n>"."""
    root = sim('get_app_container', udid, bid, 'data', check=False)
    for f in glob.glob(f'{root}/**/*.store', recursive=True):
        try:
            db = sqlite3.connect(f'file:{f}?mode=ro', uri=True, timeout=10)
            n = db.execute("select count(*), coalesce(sum(ZTITLE like 'Channel %' and abs(ZENDTIME-ZSTARTTIME-14400)<1),0) from ZEPGPROGRAM").fetchone(); db.close()
            return (*n, sum(os.path.getsize(f + x) for x in ('', '-wal') if os.path.exists(f + x)) / 1e6)
        except sqlite3.Error as e: print('store:', e, flush=True)
    return None

def alive(): return f'UIKitApplication:{bid}' in sim('spawn', udid, 'launchctl', 'list', check=False)

def run(name, app, fresh):
    if fresh: sim('uninstall', udid, bid, check=False)
    sim('install', udid, app)
    logf = os.path.abspath(f'{out}/{plat}-{name}.log')
    env = {**os.environ, 'SIMCTL_CHILD_NSUnbufferedIO': 'YES'}
    def launch(logf): subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', f'--stdout={logf}', f'--stderr={logf}', udid, bid, '-uiTestDispatcharr', 'http://127.0.0.1:8099',
                    '-whatsNew.permanentlyDisabled', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-defaultLiveTVView', 'guide'], check=True, env=env, timeout=300)
    launch(logf)
    t0 = time.time(); last = None; since = t0; steps = []
    while time.time() - t0 < 420:
        time.sleep(10); c = count(); t = int(time.time() - t0)
        if c and (c[0], c[1]) != last: last = (c[0], c[1]); since = time.time(); steps.append(f'{t}s {c[0]}/{c[1]}')
        if last and last[0] and t > 150 and time.time() - since > 75: break
    ok = alive(); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png', check=False)
    sim('terminate', udid, bid, check=False); time.sleep(3); c = count()
    if fresh:
        # A new install asks about sync over the guide, once. The picture is of the next start; the count above is not.
        launch(logf + '.again.log'); time.sleep(45); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-again.png', check=False)
        sim('terminate', udid, bid, check=False)
    say(f'{plat} {name}: ' + (f'{c[0]} programs stored, {c[1]} of them made up, {c[2]:.1f} MB' if c else 'NO STORE') + ('' if ok else ', APP NOT RUNNING AT THE END'))
    say('   programs/made up over time: ' + ', '.join(steps))
    return c

failed = False
for r in range(1, rounds + 1):
    a = run(f'round{r}-1-parent-new-install', before, True)
    b = run(f'round{r}-2-fix-over-it', after, False)
    c = run(f'round{r}-3-fix-new-install', after, True)
    good = bool(a and b and c) and a[1] > 0 and b[1] == 0 and c[1] == 0 and b[0] > 0 and c[0] > 0
    say(f'{plat} round {r}: ' + ('fault on the parent, gone with the fix' if good else 'NOT AS EXPECTED')); failed |= not good
sys.exit(failed)
