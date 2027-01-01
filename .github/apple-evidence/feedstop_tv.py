"""FORK-ONLY. Issue 268 on Apple TV: does the blackout check find the working stream of a channel, asked for and by itself?
blackout_tv.py tvOS <simulator id> <app> <out dir> <rounds>. Only the new code: the parent has nothing to press."""
import copy, glob, json, os, plistlib, subprocess, sys, threading, time, urllib.request
plat, udid, app, out, rounds = *sys.argv[1:5], int(sys.argv[5]); out = os.path.abspath(out)
bid = plistlib.load(open(f'{app}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-feedstop.txt', 'a')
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
# name: channel, the stream that is stopped 12 s after the button found it, how, for how long, seconds to look after that, the stream that should play at the end
PARTS = {'away-30-s': (5, 503, 'closed', 30, 110, 3), 'gone': (5, 503, 'closed', 400, 110, 1), 'silent-other-feed': (9, 902, 'quiet', 400, 110, 3)}
good = {p: 0 for p in PARTS}; most = 0; switches = 0
for r in range(1, rounds + 1):
    for part, (ch, stop, how, secs, look, want) in PARTS.items():
        name = f'{part}-round{r}'; plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
        for t in ts:
            old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
            t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
            for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(BO_OUT=out, BO_NAME=name, BO_CHANNEL=str(ch), BO_PRESSES='1', BO_LOOK=str(look + 15))
        # The test's remote can miss the menu. Then the feed was never stopped and the round says nothing about the app: it is done again, and not counted.
        for again in range(3):
            for x in glob.glob(f'{out}/{plat}-{name}[.-]*'): os.remove(x)
            f = os.path.join(os.path.dirname(runs[0]), f'bo-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); t0 = time.time()
            subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True, timeout=120); ask('/ctl/reset')
            this = object()
            def breaker(mine=this):
                f = f'{out}/{plat}-{name}-marks.txt'
                while mine is this and time.time() - t0 < 500:
                    if os.path.exists(f) and 'SAYS Playing Feed' in open(f).read():
                        time.sleep(12)
                        if mine is this: ask(f'/ctl/stop?n={stop}&how={how}&s={secs}')
                        return
                    time.sleep(.5)
            threading.Thread(target=breaker, daemon=True).start()
            try: p = subprocess.run(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/Blackout/testBlackout'], capture_output=True, text=True, timeout=600); tail = p.stdout[-2500:] + p.stderr[-1000:]
            except subprocess.TimeoutExpired as e: tail = 'took too long ' + str((e.stdout or b'')[-2500:])
            log = ask('/ctl/log'); read = lambda f: open(f).read() if os.path.exists(f) else ''
            text, marks = read(f'{out}/{plat}-{name}.log'), read(f'{out}/{plat}-{name}-marks.txt')
            if again == 2 or any(x[1] == 'stopped' for x in log) or not ('NOT CHOSEN' in text or 'NOT OPENED' in text): break
            say(f'{plat} {name}: not counted, the remote missed the menu; once more')
        for l in text.splitlines(): say(f'{plat} {name}: {l}')
        if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(tail)
        t1 = next((x[0] for x in log if x[1] == 'open'), t0); events = [(x[0], 'stream ' + (f'{x[2]} opened: feed {x[4]}, {x[5]}, asked for {x[6]}' if x[1] == 'open' else f'{x[2]} closed' if x[1] == 'closed' else ' '.join(map(str, x[1:])))) for x in log]
        said = [l.split(' ', 1) for l in marks.splitlines() if ' SAYS ' in l]; events += [(float(a), 'the screen ' + b.replace('SAYS', 'says:', 1)) for a, b in said]
        for t, x in sorted(events): say(f'   {t - t1:6.1f} s {x}')
        # How many streams were open at once, longer than the half second the server needs to notice that one was closed.
        ends = {x[2]: x[0] for x in log if x[1] == 'closed'}; opens = [(x[0], ends.get(x[2], time.time())) for x in log if x[1] == 'open']
        over = max((min(b, d) - max(a, c) for i, (a, b) in enumerate(opens) for c, d in opens[i + 1:]), default=0); most = max(most, over)
        switches += sum(x[1] == 'change_stream' for x in log); got = [x[4] for x in log if x[1] == 'open']
        t2 = next((x[0] for x in log if x[1] == 'stopped'), None)
        last = ([x[4] for x in log if x[1] == 'open'] or [None])[-1]; ok = 'DONE' in text and t2 is not None and last == want and bool(t2 and any(x[1] == 'open' and x[0] > t2 for x in log)); good[part] += ok
        say(f'{plat} {name}: {"AS WANTED" if ok else "NOT AS WANTED"}; feeds opened {got}, longest time with two streams open {over:.1f} s, took {time.time() - t0:.0f} s')
for p, n in good.items(): say(f'{plat} {p} (channel {PARTS[p][0]}): back to a playing picture as wanted {n} of {rounds} times')
say(f'{plat} longest time with two streams open at once {most:.1f} s; tries to switch the channel for everybody {switches}')
ok = all(n == rounds for n in good.values()) and most < 1 and not switches; say('ALL AS WANTED' if ok else 'NOT ALL AS WANTED'); sys.exit(not ok)
