"""FORK-ONLY. Issue 258 on Apple TV: how far is the sound from the picture, and does Audio Sync move it, keep it for the channel and leave other channels alone?
sync_tv.py tvOS <simulator id> <parent.app> <new.app> <out dir> <rounds>
The sound is recorded on the Mac, the white pictures are noted by a hook in the app; both clocks are the Mac's. The recording has a delay of its own,
so every number is compared with channel 1 at 0 ms, whose flash and beep belong together."""
import copy, glob, json, os, plistlib, re, statistics, subprocess, sys, time, urllib.request
def pairs(beeps, flashes):
    """For each flash the beep nearest to it, within 4.9 s: beep minus flash in ms."""
    return [round(min((b - f for b in beeps), key=abs) * 1000) for f in flashes if any(abs(b - f) < 4.9 for b in beeps)]
def main():
    plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
    bid = plistlib.load(open(f'{after}/Info.plist', 'rb'))['CFBundleIdentifier']
    report = open(f'{out}/{plat}-sync.txt', 'a'); sound = f'{out}/{plat}-sound.txt'
    def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
    ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p, timeout=20).read())
    sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True, timeout=180)
    lines = lambda f: [(float(a), b) for a, b in re.findall(r'^([\d.]+) (.*)$', open(f).read() if os.path.exists(f) else '', re.M)]
    runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'sy-' not in f]; assert len(runs) == 1, runs
    base = plistlib.load(open(runs[0], 'rb'))
    def targets(x):
        if isinstance(x, dict):
            if 'TestBundlePath' in x: yield x
            else:
                for v in x.values(): yield from targets(v)
        elif isinstance(x, list):
            for v in x: yield from targets(v)
    def plain(name, app, ch, ms, look):
        """No remote: the app opens the channel; `ms` is saved for it first (None: whatever is there)."""
        f = f'{out}/{plat}-{name}.log'; marks = f'{out}/{plat}-{name}-marks.txt'
        p = sim('launch', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestM3U', 'http://127.0.0.1:8099/list.m3u', '-whatsNew.permanentlyDisabled', 'YES', '-dsyncUpgradeOfferDeclined', 'YES',
                '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-liveRewindEnabled', 'YES', '-uiTestMarks', marks, '-uiTestChannel', str(ch), *([] if ms is None else ['-uiTestSync', str(ms).replace('-', 'minus')]))
        assert p.returncode == 0, p.stderr
        t0 = time.time(); start = None
        while time.time() - t0 < 120 and not start: time.sleep(0.5); start = next((t for t, x in lines(marks) if x == 'PICTURE'), None)
        time.sleep(look if start else 0); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}.png'); sim('terminate', udid, bid)
    def remote(name, app, ch, presses, back=0):
        plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(SY_OUT=out, SY_NAME=name, SY_CHANNEL=str(ch), SY_PRESSES=str(presses), SY_BACK=str(back), SY_BEFORE='50' if back else '38', SY_AFTER='38' if presses else '3')
        f = os.path.join(os.path.dirname(runs[0]), f'sy-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb'))
        try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Sync/testSync'], capture_output=True, text=True, timeout=420); tail = p.stdout[-2500:] + p.stderr[-1000:]
        except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
        for t, x in lines(f'{out}/{plat}-{name}.log'): say(f'{plat} {name}: {x[:400]}')
        if not any(x == 'DONE' for _, x in lines(f'{out}/{plat}-{name}.log')): say(f'{plat} {name}: NOT FINISHED'); say(tail)
    got = {}
    def part(r, key, how, *a, **k):
        name = f'{key}-round{r}'; ask('/ctl/reset'); t0 = time.time(); how(name, *a, **k); t1 = time.time(); time.sleep(1.5); log = ask('/ctl/log')
        marks = lines(f'{out}/{plat}-{name}-marks.txt'); test = lines(f'{out}/{plat}-{name}.log'); first = next((t for t, x in marks if x == 'PICTURE'), None)
        beeps = [t for t, x in lines(sound) if x == 'BEEP' and t0 < t < t1]; flashes = [t for t, x in marks if x.startswith('FLASH')]; press = next((t for t, x in test if x == 'FIRST PRESS'), None); last = next((t for t, x in test if x == 'LAST PRESS'), None)
        cut = (press, last + 6) if press else (1e12, 1e12)
        a, b = pairs(beeps, [f for f in flashes if f < cut[0]]), pairs(beeps, [f for f in flashes if f > cut[1]])
        stood = [float(x.split()[1]) for t, x in marks if x.startswith('STOOD')]; items = sum(x == 'ITEM' for _, x in marks); behind = [(t, float(x.split()[1])) for t, x in marks if x.startswith('BEHIND')]
        opened = [x[2] for x in log if x[1] == 'opened']; got[(r, key)] = {'a': a, 'b': b, 'opened': opened, 'items': items, 'behind': ([v for t, v in behind if t < cut[0]][-2:], [v for t, v in behind if t > cut[1]][:3]), 'stood': stood,
            'wait': first - next((x[0] for x in log if x[1] == 'opened'), first) if first else None}
        g = got[(r, key)]; say(f'{plat} {name}: beep minus flash {a} ms' + (f', after the presses {b} ms' if press else '') + f'; {len(flashes)} flashes, {len(beeps)} beeps; picture after {g["wait"] if g["wait"] is None else round(g["wait"], 1)} s; '
            f'picture stood {stood} s; player items {items}; channel opened {len(opened)} times; seconds behind live before {g["behind"][0]} and after {g["behind"][1]}')
    for r in range(1, rounds + 1):
        sim('uninstall', udid, bid); p = sim('install', udid, before); assert p.returncode == 0, p.stderr
        part(r, 'parent-early', remote, before, 2, 0)
        sim('uninstall', udid, bid); p = sim('install', udid, after); assert p.returncode == 0, p.stderr
        part(r, 'new-together', plain, after, 1, None, 42)
        part(r, 'new-early-pressed', remote, after, 2, 10)
        part(r, 'new-early-next-start', plain, after, 2, None, 42)
        part(r, 'new-together-again', plain, after, 1, None, 42)
        for ms in (-200, 3000, -3000): part(r, f'new-together-{ms}', plain, after, 1, ms, 42)
        part(r, 'new-rewound', remote, after, 1, 5, back=25)
        part(r, 'new-hevc', plain, after, 3, None, 42); part(r, 'new-hevc-1000', plain, after, 3, 1000, 42); part(r, 'new-hevc--1000', plain, after, 3, -1000, 42)
    zero = [x for r in range(1, rounds + 1) for x in got[(r, 'new-together')]['a']]
    if not zero: say('NO SOUND AND PICTURE TO COMPARE'); sys.exit(1)
    delay = statistics.median(zero); say(f'{plat} channel 1 at 0 ms: beep {delay:.0f} ms after the flash, from {min(zero)} to {max(zero)}: the delay of the recording. Below it is taken off.')
    ok = True
    def judge(key, which, want, words, must=True):
        nonlocal ok
        v = [x - delay for r in range(1, rounds + 1) for x in got[(r, key)][which]]; near = [x for x in v if abs(x - want) <= 80]; good = len(v) >= 2 * rounds and abs(statistics.median(v) - want) <= 40 and len(near) >= (.8 if 'pressed' in key or 'parent' in key or 'rewound' in key else 1) * len(v)
        if must: ok &= good
        say(f'{plat} {words}: ' + (f'sound {statistics.median(v):+.0f} ms from the picture ({min(v):+.0f} to {max(v):+.0f}, {len(near)} of {len(v)} within 80 ms)' if v else 'nothing measured') + f', should be {want:+d}: {"yes" if good else "NO"}')
    judge('parent-early', 'a', -1000, 'parent, the channel with early sound')
    judge('new-early-pressed', 'a', -1000, 'new code, the same channel before anything is pressed')
    judge('new-early-pressed', 'b', 0, 'after ten presses of "Audio later +100 ms"')
    judge('new-early-next-start', 'a', 0, 'the same channel after the app was closed and opened')
    judge('new-together-again', 'a', 0, 'the other channel')
    for ms in (-200, 3000, -3000): judge(f'new-together-{ms}', 'a', ms, f'a channel in sync, set to {ms} ms')
    base5 = [x for r in range(1, rounds + 1) for x in got[(r, 'new-rewound')]['a']]
    judge('new-rewound', 'b', -2500, 'rewound 25 s, five presses from -3000 ms')
    judge('new-hevc', 'a', 0, 'HEVC at 0 ms', False); judge('new-hevc-1000', 'a', 1000, 'HEVC, set to 1000 ms', False); judge('new-hevc--1000', 'a', -1000, 'HEVC, set to -1000 ms', False)
    once = all(len(g['opened']) == 1 for g in got.values()); ok &= once; say(f'{plat} every channel opened once, also while the sound was moved: {once}')
    for r in range(1, rounds + 1): g = got[(r, 'new-rewound')]; near = bool(g['behind'][0] and g['behind'][1]) and abs(g['behind'][0][-1] - g['behind'][1][0]) < 8; ok &= near; say(f'{plat} round {r}, rewound: {g["behind"][0]} s behind live before the presses, {g["behind"][1]} after: {"same place" if near else "MOVED"}')
    for key in ('new-together', 'new-together-again', 'new-early-next-start', 'new-together--200', 'new-together-3000', 'new-together--3000', 'new-hevc', 'new-hevc-1000', 'new-hevc--1000'):
        long = [[x for x in got[(r, key)]['stood'] if x > 1] for r in range(1, rounds + 1)]; calm = not any(long); ok &= calm or 'hevc' in key
        say(f'{plat} {key}: picture after {[g and round(g, 1) for g in (got[(r, key)]["wait"] for r in range(1, rounds + 1))]} s, stood still longer than 1 s: {long}')
    say('ALL AS WANTED' if ok else 'NOT ALL AS WANTED'); sys.exit(not ok)
if __name__ == '__main__': main()
