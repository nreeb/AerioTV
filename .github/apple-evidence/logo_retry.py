"""FORK-ONLY. Issue 284 on Apple TV: do channel logos come back by themselves after the server refused them once?
logo_retry.py tvOS <simulator id> <before.app> <after.app> <out dir> <rounds>. Each round is a new install of each build. The server refuses the logos while the
guide opens and is good again 15 s after the first refusal; the guide is then left alone for 100 s; then one tab away and back."""
import copy, glob, json, os, plistlib, struct, subprocess, sys, time, urllib.request

plat, udid, before, after, out, rounds = *sys.argv[1:6], int(sys.argv[6])
bid = plistlib.load(open(f'{before}/Info.plist', 'rb'))['CFBundleIdentifier']
os.makedirs(out, exist_ok=True); report = open(f'{out}/{plat}-logos.txt', 'a')
def say(x): print(x, flush=True); report.write(x + '\n'); report.flush()
runs = [f for f in glob.glob('build/Build/Products/*.xctestrun') if 'logo-' not in f]; assert len(runs) == 1, runs
base = plistlib.load(open(runs[0], 'rb'))
def targets(x):
    if isinstance(x, dict):
        if 'TestBundlePath' in x: yield x
        else:
            for v in x.values(): yield from targets(v)
    elif isinstance(x, list):
        for v in x: yield from targets(v)

ask = lambda p: urllib.request.urlopen('http://127.0.0.1:8099' + p, timeout=20).read().decode()
def pink(png):
    """Pink pixels of 1000, from a small copy of the picture."""
    if not os.path.exists(png): return None
    subprocess.run(['sips', '-s', 'format', 'bmp', '--resampleWidth', '960', png, '--out', '/tmp/logo.bmp'], capture_output=True)
    return pink_bmp('/tmp/logo.bmp')
def pink_bmp(path):
    b = open(path, 'rb').read(); at, = struct.unpack_from('<I', b, 10); w, h = struct.unpack_from('<ii', b, 18); bits, = struct.unpack_from('<H', b, 28); h = abs(h); n = bits // 8; line = (w * n + 3) // 4 * 4
    hit = sum(1 for y in range(h) for x in range(at + y * line, at + y * line + w * n, n) if b[x] > 170 and b[x + 1] < 110 and b[x + 2] > 170); return round(1000 * hit / (w * h), 1)
def go(name, app):
    subprocess.run(['xcrun', 'simctl', 'uninstall', udid, bid], capture_output=True); ask('/ctl/bad'); b = f'{out}/{plat}-{name}'
    def shot(what): subprocess.run(['xcrun', 'simctl', 'io', udid, 'screenshot', f'{b}-{what}.png'], capture_output=True, timeout=120); return pink(f'{b}-{what}.png')
    plan = copy.deepcopy(base); ts = [t for t in targets(plan) if 'UITargetAppPath' in t]; assert ts, 'no app to test in the plan'
    for t in ts:
        old = t['UITargetAppPath']; t['UITargetAppPath'] = os.path.abspath(app)
        t['DependentProductPaths'] = [os.path.abspath(app) if p == old else p for p in t.get('DependentProductPaths', [])]
        for k in ('EnvironmentVariables', 'TestingEnvironmentVariables'): t.setdefault(k, {}).update(ROWS_OUT=out, ROWS_NAME=name)
    f = os.path.join(os.path.dirname(runs[0]), f'logo-{name}.xctestrun'); plistlib.dump(plan, open(f, 'wb')); x = open(f'/tmp/{name}.txt', 'w')
    p = subprocess.Popen(['xcodebuild', 'test-without-building', '-xctestrun', f, '-destination', f'platform=tvOS Simulator,id={udid}', '-only-testing:AerioTVUITests/LogoRetry/testLogos'], stdout=x, stderr=subprocess.STDOUT)
    t0 = time.time(); log = []
    while not log and time.time() - t0 < 400 and p.poll() is None: time.sleep(1); log = json.loads(ask('/ctl/log'))
    if not log: say(f'{plat} {name}: NO LOGO ASKED FOR'); shot('nothing'); p.kill(); say(open(f'/tmp/{name}.txt').read()[-2500:]); return None
    time.sleep(max(0, log[0][0] + 9 - time.time())); a = shot('1-refused'); time.sleep(max(0, log[0][0] + 15 - time.time())); refused = json.loads(ask('/ctl/log')); ask('/ctl/good'); t1 = time.time()
    time.sleep(25); early = shot('2-good-for-25s'); time.sleep(max(0, t1 + 100 - time.time())); late = shot('3-good-for-100s'); again = [l for l in json.loads(ask('/ctl/log')) if l[2]]
    open(f'{b}-go.txt', 'w').write('go'); 
    try: p.wait(300)
    except subprocess.TimeoutExpired: p.kill()
    os.remove(f'{b}-go.txt'); text = open(f'{b}.log').read() if os.path.exists(f'{b}.log') else ''
    if 'DONE' not in text: say(f'{plat} {name}: NOT FINISHED'); say(open(f'/tmp/{name}.txt').read()[-2500:])
    back = pink(f'{b}-5-back.png')
    say(f'{plat} {name}: {len(refused)} logo requests refused for {len({l[1] for l in refused})} channels; pink on screen {a} of 1000; server good again: after 25 s {early}, after 100 s {late}, logos asked for again {len(again)}'
        + (f', the first {again[0][0] - t1:.0f} s after it was good' if again else '') + f'; one tab away and back: {back}')
    return a, late, back
got = {'parent': [], 'fix': []}
for r in range(1, rounds + 1):
    for build, app in ((('parent', before), ('fix', after)) if r % 2 else (('fix', after), ('parent', before))): got[build].append(go(f'{build}-round{r}', app))
for build, l in got.items():
    l = [x for x in l if x]; say(f'{plat} {build}: logos there after 100 s in {sum((x[1] or 0) > 1 for x in l)} of {len(l)} rounds, after one tab away and back in {sum((x[2] or 0) > 1 for x in l)} of {len(l)}')
ok = all(x and x[0] < 1 and x[1] < 1 for x in got['parent']) and all(x and x[0] < 1 and x[1] > 1 for x in got['fix'])
say('fault on the parent, gone with the fix' if ok else 'NOT AS EXPECTED'); sys.exit(not ok)
