import subprocess, json, os, sys
def run(*a): return subprocess.run(a, capture_output=True, text=True)
def pk(f, s):
    r = json.loads(run('ffprobe','-v','error','-select_streams',s,'-show_entries','packet=pts,flags,size','-of','json',f).stdout)
    return [(int(p['pts']), p['flags'], int(p['size'])) for p in r['packets'] if 'pts' in p]
tool = sys.argv[1]; bad = 0
for codec in ('ac3','aac'):
    d = f'/tmp/{codec}'; os.makedirs(d, exist_ok=True); src = f'{d}/src.ts'
    print(run('ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=s=640x360:r=30','-f','lavfi','-i','sine=440:sample_rate=48000',
        '-t','30','-c:v','libx264','-g','75','-bf','2','-sc_threshold','0','-c:a',codec,'-f','mpegts',src).stderr)
    b = open(src,'rb').read(); keys = [p for p,f,_ in pk(src,'v') if 'K' in f]
    def pes(p):
        i = 4 if (p[3]>>4)&3==1 else 5+p[4]
        q = p[i+9:i+14]; return (q[0]>>1&7)<<30|q[1]<<22|(q[2]>>1)<<15|q[3]<<7|q[4]>>1
    psi = {}; segs = []; cur = None; held = []
    for i in range(0,len(b),188):
        p = b[i:i+188]; pid = (p[1]&31)<<8|p[2]; pusi = p[1]&64
        if pid in (0,4096): psi[pid] = p; continue
        if pid == 256 and pusi and pes(p) in keys:
            segs.append([pes(p), bytearray(psi[0]+psi[4096])])
        if not segs: continue
        if pid == 257:                      # whole audio PES per segment, as the remuxer does
            if pusi:
                segs[-1][1] += b''.join(held); held = [p]
            elif held: held.append(p)
        elif pid == 256: segs[-1][1] += p
    rows = []
    for n in range(len(segs)-1):
        open(f'{d}/seg{n}.ts','wb').write(segs[n][1]); rows.append(f'seg{n}.ts,{segs[n][0]/90000:.9f},{segs[n+1][0]/90000:.9f}')
    open(f'{d}/list.csv','w').write('\n'.join(rows))
    orig = {p for p,_,_ in pk(src,'a')}
    for ms in (3000,1000,200,-200,-1000,-3000):
        print(codec, run(tool, d, str(ms), '257').stdout.strip()); f = f'{d}/out{ms}/all.ts'
        a, v = pk(f,'a'), pk(f,'v'); err = run('ffmpeg','-v','error','-i',f,'-f','null','-').stderr.strip()
        step = {a[i+1][0]-a[i][0] for i in range(len(a)-1)}
        moved = all(any(abs(p-ms*90-o)<=1 for o in (p-ms*90, )) for p,_,_ in a) and len({p-ms*90 for p,_,_ in a}&orig) > len(a)*0.9
        ok = moved and max(step) <= min(step)+2 and not err
        bad += not ok
        print('   ', 'ok' if ok else 'BAD', len(a), 'sounds', len(v), 'pictures, sound', round((a[0][0]-v[0][0])/90000,3), 'to', round((a[-1][0]-v[-1][0])/90000,3), 'steps', sorted(step)[:4], 'decode errors:', err[:300] or 'none')
sys.exit(bad > 0)
