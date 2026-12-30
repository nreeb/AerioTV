"""FORK-ONLY. A made-up playlist, loopback only: cut_server.py <port>. Every channel is the same test clip at its own speed, 3 s ahead at most.
1: ends 20 s after it was opened, the next connection sends nothing, later ones are good. 2: the same, but goes quiet instead of ending.
3: good sound, every video frame damaged. 4: the clip as it is. 5: ends after 20 s, the next connection is good.
/ctl/log lists with the time what happened; /ctl/reset starts over."""
import json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from nopicture import feed
PORT = int(sys.argv[1]); CLIP = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'clip.ts'), 'rb').read(); BAD = feed(CLIP, 'damaged'); LENGTH = 170
log = []; count = {}; lock = threading.Lock()
LIST = ('#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-id="g{n}" tvg-chno="{n}" group-title="Test",Channel {n}\nhttp://127.0.0.1:{PORT}/live/{n}.ts\n' for n in range(1, 6))).encode()
def guide():
    """One program an hour, from 6 hours ago to a day ahead."""
    at = lambda t: time.strftime('%Y%m%d%H%M%S +0000', time.gmtime(t)); h = int(time.time()) // 3600
    return ('<?xml version="1.0" encoding="UTF-8"?><tv>' + ''.join(f'<channel id="g{n}"><display-name>Channel {n}</display-name></channel>' for n in range(1, 6))
        + ''.join(f'<programme start="{at(t * 3600)}" stop="{at(t * 3600 + 3600)}" channel="g{n}"><title>Program {t % 24}</title><desc>Made-up test data.</desc></programme>'
                  for n in range(1, 6) for t in range(h - 6, h + 24)) + '</tv>').encode()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def note(self, what, n, k): log.append([time.time(), what, n, k])
    def send(self, b, code=200): self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.command == 'HEAD' or self.wfile.write(b)
    def do_HEAD(self): self.send(b'')
    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/ctl/log': return self.send(json.dumps(log).encode())
        if p == '/ctl/reset': log.clear(); count.clear(); return self.send(b'"ok"')
        if p == '/list.m3u': return self.send(LIST)
        if p == '/guide.xml': return self.send(guide())
        m = re.fullmatch(r'/live/(\d)\.ts', p)
        if not m: return self.send(b'ok', 200 if p == '/' else 404)
        n = int(m[1])
        with lock: count[n] = k = count.get(n, 0) + 1
        self.note('open', n, k); self.connection.settimeout(300)
        self.send_response(200); self.send_header('Content-Type', 'video/mp2t'); self.end_headers()
        try:
            if n in (1, 2) and k == 2: return self.hush(n, k)
            data = BAD if n == 3 else CLIP; at = 0; t0 = time.time()
            while at < len(data):
                t = time.time() - t0
                if n in (1, 2, 5) and k == 1 and t > 20:
                    if n == 2: self.note('goes quiet', n, k); return self.hush(n, k)
                    return self.note('cut', n, k)
                to = min(len(data), int((t + 3) / LENGTH * len(data)) // 188 * 188)
                if to > at:
                    if at == 0: self.note('sends', n, k)
                    self.wfile.write(data[at:to]); at = to
                time.sleep(0.1)
        except OSError: self.note('left by the app', n, k)
    def hush(self, n, k):
        """Sends nothing until the app goes away."""
        self.wfile.flush(); self.connection.settimeout(None)
        if self.connection.recv(1) == b'': self.note('left by the app', n, k)
ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
