"""FORK-ONLY. Issue 253 on Apple: how long a picked movie group takes to show, alone and right after All was picked.
library_scan.py <iOS|tvOS> <simulator id> <before.app> <after.app> <out dir> <rounds>
The app loads 3,600 made-up movies itself. They are then copied inside its own database, and both builds read the same one, taking turns."""
import glob, os, plistlib, re, sqlite3, statistics, subprocess, sys, time

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-numbers.txt', 'a'); TRIES = 5
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
def sim(*a, check=True): return subprocess.run(['xcrun', 'simctl', *a], check=check, capture_output=True, text=True, timeout=600).stdout.strip()
def database(): return next(iter(glob.glob(sim('get_app_container', udid, bid, 'data') + '/**/vod-catalog.sqlite', recursive=True)), None)
def stop(): sim('terminate', udid, bid, check=False); time.sleep(3)
def launch(name, *extra):
    log = os.path.abspath(f'{out}/{plat}-{name}.log')
    subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', f'--stdout={log}', f'--stderr={log}', udid, bid, '-uiTestDispatcharr', 'http://127.0.0.1:8099',
                    '-whatsNew.permanentlyDisabled', 'YES', '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'movies', *extra], check=True, timeout=300)
    return log

def load():
    sim('uninstall', udid, bid, check=False); sim('install', udid, before); launch('load'); t0 = time.time(); n = done = 0
    while time.time() - t0 < 600 and not done:
        time.sleep(5); f = database()
        if not f: continue
        try:
            db = sqlite3.connect(f'file:{f}?mode=ro', uri=True, timeout=10); n = db.execute("select count(*) from vod_title where kind='m'").fetchone()[0]
            done = n >= 3600 and db.execute("select count(*) from vod_sweep_state where kind='m' and open=0 and completedAt is not null").fetchone()[0]; db.close()
        except sqlite3.Error as e: print('database:', e, flush=True)
    time.sleep(5); sim('io', udid, 'screenshot', f'{out}/{plat}-load.png', check=False); stop()
    say(f'{plat}: the app loaded {n} movies by itself in {time.time() - t0:.0f} s' + ('' if done else f', NOT FINISHED, database {database()}'))
    if not done:
        if database(): say(str(sqlite3.connect(database()).execute('select kind, count(*) from vod_title group by 1').fetchall()))
        sys.exit(1)

def grow(copies):
    """Until there are <copies> of each movie. Same group, another id, title and sort key."""
    db = sqlite3.connect(database(), timeout=60, isolation_level=None); cols = [r[1] for r in db.execute('pragma table_info(vod_title)') if r[1] != 'id']
    have = db.execute("select count(*) from vod_title where kind='m'").fetchone()[0] // 3600; first = "itemKey not like '%-c%' and kind='m'"; db.execute('begin')
    for c in range(have, copies):
        new = {'itemKey': f"itemKey||'-c{c}'", 'title': f"title||' c{c:02d}'", 'payload': f"cast(replace(cast(payload as text),'\"'||itemKey||'\"','\"'||itemKey||'-c{c}\"') as blob)"}
        new.update({k: f"{k}||' c{c:02d}'" for k in ('sortKey', 'normTitle', 'cleanTitle', 'searchText')})
        db.execute(f"insert into vod_title({','.join(cols)}) select {','.join(new.get(k, k) for k in cols)} from vod_title where {first}")
    db.execute('commit'); n, g = db.execute("select count(*), sum(category='Group 03') from vod_title where kind='m'").fetchone()
    p = db.execute("select cast(payload as text) from vod_title where itemKey like '%-c%' limit 1").fetchone()[0]; assert '-c' in p, 'the copies keep the id of their movie: ' + p[:200]
    db.execute('pragma wal_checkpoint(truncate)'); db.close(); say(f'{plat}: {n} movies now, {g} of them in Group 03, {os.path.getsize(database()) / 1e6:.0f} MB'); return n

T = {}
def measure(size, sort, build, app, r):
    sim('install', udid, app); name = f'{size}-{sort}-{build}-round{r}'; log = launch(name, '-moviesSortOrder', sort, '-uiTestPicks', str(TRIES)); t0 = time.time(); text = ''
    while time.time() - t0 < 600 and '[PICKS] done' not in text: time.sleep(2); text = open(log, errors='replace').read()
    sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png', check=False); stop()
    for how, ms, n in re.findall(r'\[PICKS\] try \d+ (\w+) (\d+) ms, (\d+) movies', text):
        assert int(n) == size // 12, f'the grid held {n} movies'
        T.setdefault((size, sort, build, how), []).append(int(ms))
    if '[PICKS] done' not in text or 'TIMEOUT' in text: say(f'{plat} {name}: NOT FINISHED'); say(text[-1500:])

load(); bad = False
for copies in (37, 96):
    size = grow(copies)
    for sort in ('titleAZ', 'yearNewest'):
        for r in range(1, rounds + 1):
            for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))): measure(size, sort, build, app, r)
        m = {}
        for build in ('parent', 'fix'):
            for how in ('alone', 'after'):
                v = sorted(T.get((size, sort, build, how), [])); m[build, how] = statistics.median(v) if v else None
                say(f'{plat} {size} movies, {sort}, {build}, Group 03 {"alone" if how == "alone" else "0.1 s after All"}: ' + (f'{m[build, how]:.0f} ms ({v[0]} to {v[-1]}, {len(v)} tries)' if v else 'NOTHING'))
        if None in m.values() or m['fix', 'after'] >= m['parent', 'after']: bad = True; say('NOT BETTER WITH THE FIX')
sys.exit(bad)
