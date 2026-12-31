"""FORK-ONLY. Issue 240: a made-up playlist, loopback only: bursty_server.py <port>. Every channel is the same test clip, 3 s ahead of real time at most.
1 to 8: from the 60th second on nothing comes for 4 to 10 s in every 30 s, then all of it at once, so the feed keeps up overall (the same silences as
in the Android check). 9 and 10: 0.7 s of video for every second, truly too slow. Counted from the first request after /ctl/reset. /ctl/log lists what happened."""
import bisect, json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT = int(sys.argv[1]); CLIP = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'clip.ts'), 'rb').read()
GAPS = [6, 4, 8, 5, 10, 7, 4, 9, 6, 10, 5, 8]
at, sec = [], []   # where the clip is after how many seconds, from its own clock
for i in range(0, len(CLIP), 188):
    if CLIP[i + 3] & 32 and CLIP[i + 4] >= 7 and CLIP[i + 5] & 16:
        b = CLIP[i + 6:i + 11]; at.append(i); sec.append((int.from_bytes(b[:4], 'big') << 1 | b[4] >> 7) / 90000)
first = sec[0]; sec = [x - first for x in sec]
def ready(n, t):
    if n > 8: return 3 + .7 * t
    k = int(t // 30) - 2
    if k >= 0 and t % 30 < GAPS[k % len(GAPS)]: t -= t % 30
    return t + 3
def upto(s): k = bisect.bisect_right(sec, s); return at[k] if k < len(at) else len(CLIP)
log = []; begun = {}; live = [0, 0]; lock = threading.Lock()
LIST = ('#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-chno="{n}" group-title="Test",Channel {n}\nhttp://127.0.0.1:{PORT}/live/{n}.ts\n' for n in range(1, 11))).encode()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, b, code=200): self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.command == 'HEAD' or self.wfile.write(b)
    def do_HEAD(self): self.send(b'')
    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/ctl/log': return self.send(json.dumps({'most live connections at once': live[1], 'log': log}).encode())
        if p == '/ctl/reset': log.clear(); begun.clear(); live[1] = live[0]; return self.send(b'"ok"')
        if p == '/list.m3u': return self.send(LIST)
        m = re.fullmatch(r'/live/(\d+)\.ts', p)
        if not m: return self.send(b'ok', 200 if p == '/' else 404)
        n = int(m[1])
        with lock: live[0] += 1; live[1] = max(live); again = n in begun; t0 = begun.setdefault(n, time.time())
        log.append([time.time(), 'opened again' if again else 'opened', n]); self.connection.settimeout(300)
        try:
            self.send_response(200); self.send_header('Content-Type', 'video/mp2t'); self.end_headers(); pos = upto(max(0, ready(n, time.time() - t0) - 3)) if again else 0
            while pos < len(CLIP):
                to = upto(ready(n, time.time() - t0))
                if to > pos: self.wfile.write(CLIP[pos:to]); pos = to
                time.sleep(0.02)
        except OSError: pass
        finally:
            log.append([time.time(), 'left', n])
            with lock: live[0] -= 1
if __name__ == '__main__': ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
