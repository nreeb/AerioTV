"""FORK-ONLY. Issue 240 on Apple TV: a live channel that goes silent now and then but keeps up overall. Is it read as too slow, and how often does the picture stop?
bursty_feed.py tvOS <simulator id> <parent.app> <fix.app> <out dir> <rounds>
Every pair of plays has a channel of its own, because the app keeps what it learned per channel: first with nothing learned, then once more."""
import json, os, plistlib, re, subprocess, sys, time, urllib.request
def read(text):
    """What one play's log says."""
    n = lambda q: text.count(q); t = [(float(a), b) for a, b in re.findall(r'\[WATCH\] ([\d.]+) (PICTURE|STANDS|MOVES)', text)]
    ends = [float(x) for x in re.findall(r'\[WATCH\] ([\d.]+) ', text)]; still = []; since = None
    for x, what in t:
        if what == 'STANDS': since = x
        elif since: still.append(x - since); since = None
    if since and ends: still.append(max(ends) - since)
    return {'picture': next((x for x, what in t if what == 'PICTURE'), None), 'still': [round(x, 1) for x in still],
            'held': n('holding after stall until') + n('repeat stall: holding'), 'skipped': [float(x) for x in re.findall(r'gate skipped: upstream rate ([\d.]+)', text)],
            'gave up': n('resume gate released after'), 'learned': re.findall(r'live edge offset (\d+s -> \d+s)', text), 'not learned': n('ignored: upstream below real time')}
def main():
    plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6]); out = os.path.abspath(out)
    bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
    os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-bursty.txt', 'a'); got = {}
    def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
    sim = lambda *a: subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True)
    ask = lambda p: json.loads(urllib.request.urlopen('http://127.0.0.1:8099' + p).read())
    def play(build, n, which, long):
        name = f'{build}-channel{n}-{which}'; f = f'{out}/{plat}-{name}.log'; ask('/ctl/reset')
        p = sim('launch', f'--stdout={f}', f'--stderr={f}', udid, bid, '-uiTestM3U', 'http://127.0.0.1:8099/list.m3u', '-whatsNew.permanentlyDisabled', 'YES',
                '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-uiTestWalk', str(n)); assert p.returncode == 0, p.stderr
        t0 = time.time(); start = None
        while time.time() - t0 < 100 and not start: time.sleep(0.5); start = next((e[0] for e in ask('/ctl/log')['log'] if e[1] == 'opened'), None)
        if not start: say(f'{plat} {name}: NOT OPENED'); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-not-opened.png'); return
        time.sleep(max(0, start + 40 - time.time())); sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-40s.png')
        time.sleep(max(0, start + long - time.time())); s = ask('/ctl/log'); sim('terminate', udid, bid); time.sleep(3)
        g = read(open(f, errors='replace').read()); g['opened'] = sum(e[1].startswith('opened') for e in s['log'])
        first = f'{g["picture"] - start:.1f} s' if g['picture'] else 'NEVER'
        say(f'{plat} {name}, {long} s: picture after {first}; stood still {len(g["still"])} times, {sum(g["still"]):.1f} s in all {g["still"]}; held {g["held"]}, not held because "too slow" {len(g["skipped"])} {g["skipped"]}, '
            f'hold given up {g["gave up"]}; learned {g["learned"]}, not learned because "too slow" {g["not learned"]}; opened {g["opened"]} times, at once {s["most live connections at once"]}')
        if g['picture']: got.setdefault((build, which), []).append(g)
    sim('uninstall', udid, bid); apps = {'parent': before, 'fix': after}; order = ['parent', 'fix', 'fix', 'parent', 'parent', 'fix'][:2 * rounds]
    for n, build in enumerate(order, 1):
        p = sim('install', udid, apps[build]); assert p.returncode == 0, p.stderr
        play(build, n, 'first', 245); play(build, n, 'second', 155)
    for n, build in ((9, 'fix'), (10, 'parent')):
        p = sim('install', udid, apps[build]); assert p.returncode == 0, p.stderr
        play(build, n, 'slow', 120)
    for k, v in got.items():
        say(f'{plat} {k[0]}, {k[1]}: {len(v)} plays; stood still {sum(len(g["still"]) for g in v) / len(v):.1f} times and {sum(map(sum, (g["still"] for g in v))) / len(v):.1f} s a play; '
            f'held {sum(g["held"] for g in v)}, not held because "too slow" {sum(len(g["skipped"]) for g in v)}; learned in {sum(bool(g["learned"]) for g in v)} plays')
    g = lambda b, w: got.get((b, w), []); skipped = lambda b, *w: sum(len(x['skipped']) for k in w for x in g(b, k))
    whole = all(len(g(b, w)) == rounds for b in apps for w in ('first', 'second')) and all(g(b, 'slow') for b in apps)
    say(f'{plat} every play counts: {whole}; read as too slow on the parent: {skipped("parent", "first", "second")}, with the fix: {skipped("fix", "first", "second")}; the slow channel: {skipped("parent", "slow")} and {skipped("fix", "slow")}')
    ok = whole and skipped('parent', 'first', 'second') and not skipped('fix', 'first', 'second') and skipped('parent', 'slow') and skipped('fix', 'slow')
    say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
if __name__ == '__main__': main()
