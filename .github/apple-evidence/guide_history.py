"""FORK-ONLY. Issue 259 on Apple TV: what the stored guide holds with each choice, from the app's own database, and which past days the app asks the server for.
guide_history.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>. "Before" is the setting as first written, "after" has the first load keep to the limit."""
import copy, glob, json, os, plistlib, sqlite3, subprocess, sys, time, urllib.request
plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-history.txt', 'a')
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
def start(name, longest=600, *more):
    """Starts the app on Live TV, waits until the stored guide stands still, closes it. Gives the count and the past days it asked for."""
    ask('/ctl/reset'); f = f'{out}/{plat}-{name}.log'
    p = subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestDispatcharr', 'http://127.0.0.1:8099', '-whatsNew.permanentlyDisabled', 'YES',
        '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', *more], capture_output=True, text=True, timeout=300); assert p.returncode == 0, p.stderr
    t0 = since = time.time(); last = None; most = 0
    while time.time() - t0 < longest:
        time.sleep(5); c = count(); asked = len(ask('/ctl/log')); most = max(most, c[0] if c else 0)
        if c and (c[0] // 200, c[1] // 200, asked) != last: last = (c[0] // 200, c[1] // 200, asked); since = time.time()
        if last and last[1] and time.time() - t0 > 100 and time.time() - since > 50: break
    sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png'); sim('terminate', udid, bid); time.sleep(3); c = count(); past = sorted(d for d in ask('/ctl/log') if d < 0)
    say(f'{plat} {name}: {show(c)}; asked for {len(past)} past days {sorted(set(past))}; most past programs while it ran {most}')
    return c, past
def pick(name, app, page, row, choice):
    plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
    for t in ts:
        old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
        t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
        for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(PICK_OUT=out, PICK_NAME=name, PICK_PAGE=page, PICK_ROW=row, PICK_CHOICE=choice)
    f = os.path.join(os.path.dirname(runs[0]), f'pick-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb'))
    try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Choose/testChoose'], capture_output=True, text=True, timeout=900); tail = p.stdout[-2500:] + p.stderr[-1000:]
    except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
    log = f'{out}/{plat}-{name}.log'; text = open(log).read() if os.path.exists(log) else ''; good = 'CHOSEN' in text
    for l in text.splitlines(): say(f'{plat} {name}: {l}')
    if not good: say(f'{plat} {name}: NOT CHOSEN'); say(tail)
    sim('terminate', udid, bid); time.sleep(3); c = count(); say(f'{plat} {name}: right after: {show(c)}'); return good, c
def fill():
    """Two weeks of use in one go: the last stored whole past day is copied back to 14 days, for every channel."""
    root = sim('get_app_container', udid, bid, 'data'); done = 0
    for f in glob.glob(f'{root}/**/*.store', recursive=True):
        db = sqlite3.connect(f, timeout=30)
        if not db.execute("select 1 from sqlite_master where name='ZEPGPROGRAM'").fetchone(): db.close(); continue
        cols = [c[1] for c in db.execute('pragma table_info(ZEPGPROGRAM)')]; top = db.execute('select max(Z_PK) from ZEPGPROGRAM').fetchone()[0]
        today = int(time.time()) // 86400 * 86400 - 978307200
        oldest = db.execute('select min(ZSTARTTIME) from ZEPGPROGRAM').fetchone()[0]
        rows = db.execute('select * from ZEPGPROGRAM where ZSTARTTIME >= ? and ZSTARTTIME < ?', (today - 86400, today)).fetchall()
        for back in range(1, 14):
            for row in rows:
                top += 1; new = dict(zip(cols, row)); new['Z_PK'] = top; new['ZSTARTTIME'] -= back * 86400; new['ZENDTIME'] -= back * 86400
                if new.get('ZID') is not None: new['ZID'] = os.urandom(16)
                if new['ZENDTIME'] <= oldest: db.execute(f"insert into ZEPGPROGRAM ({','.join(cols)}) values ({','.join('?' * len(cols))})", [new[c] for c in cols]); done += 1
        db.execute("update Z_PRIMARYKEY set Z_MAX=? where Z_NAME='EPGProgram'", (top,)); db.commit(); db.close()
    c = count(); say(f'{plat} filled up to two weeks of use: {done} programs added, {show(c)}'); return c
ok = True
for r in range(1, rounds + 1):
    for build, app in (('fix', after), ('first', before)):
        n = f'{build}{r}'; sim('uninstall', udid, bid); sim('install', udid, app)
        start(f'{n}-1-all', 900); full = fill()
        a, _ = start(f'{n}-2-all-again'); say(f'{plat} {build}: All keeps the two weeks: {bool(a) and a[3] > 11}'); ok &= bool(a) and a[3] > 11
        good, b = pick(f'{n}-3-history-3', app, 'livetv', 'Catch-up History', '3 Days'); c, _ = start(f'{n}-4-started-again')
        small = bool(a and c) and good and c[3] < 4 and c[0] < a[0] / 2 and abs(c[1] - a[1]) < a[1] / 10
        say(f'{plat} {build}: 3 Days, at the next start: past programs {a and a[0]} to {c and c[0]}, to come {a and a[1]} to {c and c[1]}, {a and round(a[2], 1)} to {c and round(c[2], 1)} MB. The past is given back and what is to come is kept: {small}'); ok &= small
        if build == 'fix' and r == 1:
            g, _ = pick(f'{n}-5-guide-days-3', app, 'playlist', 'Guide Days', '3 Days'); d, _ = start(f'{n}-6-guide-days-started-again')
            say(f'{plat} fix: 3 Guide Days as well: to come {c and c[1]} to {d and d[1]}, {d and round(d[2], 1)} MB: {bool(d) and g and d[4] < 5}'); ok &= bool(d) and g and d[4] < 5
        sim('uninstall', udid, bid); sim('install', udid, app); _, past = start(f'{n}-7-new-install-3-days', 900, '-guide.catchupHistoryDays', '3')
        extra = sorted({d for d in past if d < -4}); say(f'{plat} {build}: a new install with 3 Days already chosen asks for {len(extra)} past days beyond the limit {extra}'); ok &= bool(extra) == (build == 'first')
say('AS EXPECTED' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
