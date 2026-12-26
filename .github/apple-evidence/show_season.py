"""FORK-ONLY. Issue 248 on Apple: which season a show opens on when season 2 is being watched.
show_season.py <iOS> <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round starts with a new install. The app loads a made-up show and marks season 2 episode 1 as watched. Then it starts again and opens the show three times."""
import os, plistlib, re, subprocess, sys, time

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-seasons.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
def sim(*a, check=True): return subprocess.run(['xcrun', 'simctl', *a], check=check, capture_output=True, text=True, timeout=600).stdout.strip()
def run(name, mode, until, limit, picture=None):
    log = os.path.abspath(f'{out}/{plat}-{name}-{mode}.log')
    subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', f'--stdout={log}', f'--stderr={log}', udid, bid, '-uiTestDispatcharr', 'http://127.0.0.1:8099',
                    '-whatsNew.permanentlyDisabled', 'YES', '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'tvshows', '-uiTestShow', mode], check=True, timeout=300)
    t0 = time.time(); text = ''
    while time.time() - t0 < limit and until not in text:
        time.sleep(1); text = open(log, errors='replace').read()
        if picture and '[SHOW] open 1 ' in text: time.sleep(2); sim('io', udid, 'screenshot', picture, check=False); picture = None
    if until not in text: sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-{mode}-stuck.png', check=False); say(f'{plat} {name}, {mode}: NOT FINISHED'); say(text[-2500:])
    sim('terminate', udid, bid, check=False); time.sleep(3)
    return text

got = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; sim('uninstall', udid, bid, check=False); sim('install', udid, app)
        if '[SHOW] marked' not in run(name, 'mark', '[SHOW] marked', 300): continue
        text = run(name, 'open', '[SHOW] done', 180, f'{out}/{plat}-{name}.png')
        s = [int(x) for x in re.findall(r'\[SHOW\] open \d season (\d+)', text)]; got[build].append(s)
        say(f'{plat} {name}: first opening after a start: season {s[:1]}, opened again: seasons {s[1:]}')
for build, v in got.items():
    first = [s[0] for s in v if s]; again = [x for s in v for x in s[1:]]
    say(f'{plat} {build}: season 2 shown {first.count(2)} of {len(first)} times on the first opening and {again.count(2)} of {len(again)} times on opening it again; season 1: {first.count(1)} and {again.count(1)}')
f = [x for s in got['fix'] for x in s]
sys.exit(len(f) != 3 * rounds or set(f) != {2} or len(got['parent']) != rounds)
