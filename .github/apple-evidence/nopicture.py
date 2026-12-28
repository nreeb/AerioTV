"""Two feeds with sound and no usable picture, made from one good MPEG-TS file of ffmpeg (video on PID 256).
damaged: every slice names a picture setup the feed never sent, so a decoder has to drop each one.
missing: the first frame's packets only, then sound alone."""
import re

def payload(ts, i):
    """Where the payload of the packet at [i] starts, or None."""
    c = ts[i + 3] >> 4 & 3
    if not c & 1: return None
    return i + 4 + (1 + ts[i + 4] if c & 2 else 0)

def feed(ts, kind):
    out = bytearray(ts); pes = 0; run = []
    def spoil():
        whole = b''.join(ts[a:b] for a, b in run); new = bytearray(whole)
        cuts = [m.end() for m in re.finditer(b'\0\0\1', whole)]
        for k, a in enumerate(cuts):
            if a < len(whole) and whole[a] & 31 in (1, 5):
                z = cuts[k + 1] - 4 if k + 1 < len(cuts) else len(whole)
                new[a + 1:z] = (b'\xb0\x15' + b'\x55' * (z - a))[:z - a - 1]
        at = 0
        for a, b in run: out[a:b] = new[at:at + b - a]; at += b - a
    for i in range(0, len(ts) - 187, 188):
        if (ts[i + 1] & 31) << 8 | ts[i + 2] != 256: continue
        start = ts[i + 1] & 64
        if start: pes += 1
        if kind == 'missing':
            if pes > 1: out[i + 1:i + 3] = b'\x1f\xff'
            continue
        if start and run: spoil(); run.clear()
        a = payload(ts, i)
        if a is not None: run.append((a, i + 188))
    if run: spoil()
    return bytes(out)
