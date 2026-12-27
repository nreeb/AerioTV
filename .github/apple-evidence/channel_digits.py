"""FORK-ONLY. Issue 246 on Apple: which channel the guide goes to when a number above 9999 is typed.
channel_digits.py <tvOS|iOS> <simulator id> <before.app> <after.app> <out dir> <rounds>
Each round starts with a new install of each build and types four numbers. 2417 and 7 are there to show that short numbers work."""
import os, plistlib, re, subprocess, sys, time

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
NUMBERS = ['12417', '13562', '2417', '7']
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-digits.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
def sim(*a, check=True): return subprocess.run(['xcrun', 'simctl', *a], check=check, capture_output=True, text=True, timeout=600).stdout.strip()

got = {'parent': [], 'fix': []}; limits = {'parent': set(), 'fix': set()}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))):
        name = f'{build}-round{r}'; sim('uninstall', udid, bid, check=False); sim('install', udid, app)
        log = os.path.abspath(f'{out}/{plat}-{name}.log'); shots = {}
        for n in NUMBERS[:2]: shots[f'typed {n},'] = f'{n}-typed'; shots[f'pressed OK after {n},'] = f'{n}-after-OK'
        subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', f'--stdout={log}', f'--stderr={log}', udid, bid, '-uiTestDispatcharr', 'http://127.0.0.1:8099',
                        '-whatsNew.permanentlyDisabled', 'YES', '-dsyncUpgradeOfferDeclined', 'YES', '-hasCompletedOnboarding', 'YES', '-defaultTab', 'livetv', '-defaultLiveTVView', 'guide',
                        '-uiTestType', ','.join(NUMBERS)], check=True, timeout=300)
        t0 = time.time(); text = ''
        while time.time() - t0 < 300 and '[DIGITS] done' not in text:
            time.sleep(.5); text = open(log, errors='replace').read()
            for q in [q for q in shots if '[DIGITS] ' + q in text]:
                p = shots.pop(q)
                if 'OK' in p: time.sleep(3)
                sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-{p}.png', check=False)
        if '[DIGITS] done' not in text: sim('io', udid, 'screenshot', f'{out}/{plat}-{name}-stuck.png', check=False); say(f'{plat} {name}: NOT FINISHED'); say(text[-2500:])
        sim('terminate', udid, bid, check=False); time.sleep(3)
        limits[build] |= set(re.findall(r'the app takes (\d+) digits', text)); row = {}
        for n in NUMBERS:
            part = re.search(rf'\[DIGITS\] typed {n}, shown (\S+), refused (\d+)(.*?)\[DIGITS\] pressed OK after {n}, message ([^\n]*)', text, re.S)
            to = part and re.search(r'\[ChannelNumber\] resolved \S+ -> .*?\(#([\d.]+)\)', part[3])
            row[n] = to[1].removesuffix('.0') if to else part[4] if part else 'not typed'
            say(f'{plat} {name}: typed {n}, on screen {part[1] if part else "?"}, went to {row[n]}')
        got[build].append(row)
for build, v in got.items():
    say(f'{plat} {build}, the app takes {sorted(limits[build])} digits: ' + '; '.join(f'{n} right {sum(x[n] == n for x in v)} of {len(v)} times' for n in NUMBERS))
ok = lambda x, ns: all(x[n] == n for n in ns)
good = len(got['fix']) == len(got['parent']) == rounds and all(ok(x, NUMBERS) for x in got['fix']) and all(ok(x, NUMBERS[2:]) and x['12417'] != '12417' and x['13562'] != '13562' for x in got['parent'])
say('fault on the parent, gone with the fix' if good else 'NOT AS EXPECTED'); sys.exit(not good)
