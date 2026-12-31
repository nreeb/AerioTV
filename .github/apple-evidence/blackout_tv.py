"""FORK-ONLY. Issue 268 on Apple TV: does the blackout check find the working stream of a channel, asked for and by itself?
blackout_tv.py tvOS <simulator id> <app> <out dir> <rounds>. Only the new code: the parent has nothing to press."""
import copy, glob, json, os, plistlib, subprocess, sys, time, urllib.request
plat, udid, app, out, rounds = *sys.argv[1:5], int(sys.argv[5]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{app}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-blackout.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'bo-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb')); ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p, timeout=20).read())
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)
# name: channel, presses (0 = by itself), seconds to look, the streams that should be opened in order, the last words
PARTS = {'button': (5, 1, 0, [1, 2, 3], 'Playing Feed 3'), 'button-two-notices': (7, 2, 0, [1, 2, 3], 'Playing Feed 3'), 'button-all-out': (6, 1, 0, [1, 2, 1, 1], 'All streams are blacked out for this channel.'),
         'itself': (5, 0, 120, [1, 2, 3], 'Playing Feed 3'), 'itself-two-notices': (7, 0, 120, [1, 2, 3], 'Playing Feed 3'), 'itself-program': (8, 0, 100, [1], None)}
good = {p: 0 for p in PARTS}; most = 0; switches = 0
for r in range(1, rounds + 1):
    for part, (ch, presses, look, want, words) in PARTS.items():
        name = f'{part}-round{r}'; plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(BO_OUT=out, BO_NAME=name, BO_CHANNEL=str(ch), BO_PRESSES=str(presses), BO_LOOK=str(look))
        f = os.path.join(os.path.dirname(runs[0]), f'bo-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); t0 = time.time()
        subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True, timeout=120); ask('/ctl/reset')
        try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Blackout/testBlackout'], capture_output=True, text=True, timeout=600); tail = p.stdout[-2500:] + p.stderr[-1000:]
        except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
        log = ask('/ctl/log'); read = lambda f: open(f).read() if os.path.exists(f) else ''
        text, marks = read(f'{out}/{plat}-{name}.log'), read(f'{out}/{plat}-{name}-marks.txt')
        for l in text.splitlines(): say(f'{plat} {name}: {l}')
        if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
        t1 = next((x[0] for x in log if x[1] == 'open'), t0); events = [(x[0], 'stream ' + (f'{x[2]} opened: feed {x[4]}, {x[5]}, asked for {x[6]}' if x[1] == 'open' else f'{x[2]} closed' if x[1] == 'closed' else ' '.join(map(str, x[1:])))) for x in log]
        said = [l.split(' ', 1) for l in marks.splitlines() if ' SAYS ' in l]; events += [(float(a), 'the screen ' + b.replace('SAYS', 'says:', 1)) for a, b in said]
        for t, x in sorted(events): say(f'   {t - t1:6.1f} s {x}')
        # How many streams were open at once, longer than the half second the server needs to notice that one was closed.
        ends = {x[2]: x[0] for x in log if x[1] == 'closed'}; opens = [(x[0], ends.get(x[2], time.time())) for x in log if x[1] == 'open']
        over = max((min(b, d) - max(a, c) for i, (a, b) in enumerate(opens) for c, d in opens[i + 1:]), default=0); most = max(most, over)
        switches += sum(x[1] == 'change_stream' for x in log); got = [x[4] for x in log if x[1] == 'open']
        last = said[-1][1][5:] if said else None; ok = 'DONE' in text and got == want and last == words; good[part] += ok
        say(f'{plat} {name}: {"AS WANTED" if ok else "NOT AS WANTED"}; feeds opened {got}, last words {last!r}, longest time with two streams open {over:.1f} s, took {time.time() - t0:.0f} s')
for p, n in good.items(): say(f'{plat} {p} (channel {PARTS[p][0]}): as wanted {n} of {rounds} times')
say(f'{plat} longest time with two streams open at once {most:.1f} s; tries to switch the channel for everybody {switches}')
ok = all(n == rounds for n in good.values()) and most < 1 and not switches; say('ALL AS WANTED' if ok else 'NOT ALL AS WANTED'); sys.exit(not ok)
