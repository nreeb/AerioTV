"""FORK-ONLY. Issue 258: a made-up playlist, loopback only: sync_server.py <port>. Each clip flashes white and beeps every 10 s.
Channel 1: flash and beep together. Channel 2: the beep a second before the flash, as on a channel that is out of sync. Channel 3: as 1, picture in HEVC.
At real-time speed, 6 s ahead. /ctl/log lists every stream opened and closed; /ctl/reset starts over."""
import json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT = int(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__)); LENGTH = {1: 480, 2: 480, 3: 240}
CLIP = {n: open(f'{here}/{k}.ts', 'rb').read() for n, k in ((1, 'together'), (2, 'early'), (3, 'hevc'))}
LIST = ('#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-chno="{n}" group-title="Test",Channel {n}\nhttp://127.0.0.1:{PORT}/live/{n}.ts\n' for n in CLIP)).encode()
log = []; lock = threading.Lock(); count = 0
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, b, code=200): self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.command == 'HEAD' or self.wfile.write(b)
    def do_HEAD(self): self.send(b'')
    def do_GET(self):
        global count
        p = self.path.split('?')[0]
        if p == '/ctl/log': return self.send(json.dumps(log).encode())
        if p == '/ctl/reset': log.clear(); return self.send(b'"ok"')
        if p == '/list.m3u': return self.send(LIST)
        m = re.fullmatch(r'/live/(\d+)\.ts', p)
        if not m: return self.send(b'ok', 200 if p == '/' else 404)
        with lock: count += 1; me = count
        data = CLIP[int(m[1])]; rate = len(data) / LENGTH[int(m[1])]; t0 = time.time(); sent = 0; log.append([t0, 'opened', int(m[1]), me]); self.connection.settimeout(30)
        try:
            self.send_response(200); self.send_header('Content-Type', 'video/mp2t'); self.end_headers()
            while sent < len(data):
                due = min(len(data), int((time.time() - t0 + 6) * rate) // 188 * 188)
                if due > sent: self.wfile.write(data[sent:due]); self.wfile.flush(); sent = due
                time.sleep(0.05)
        except OSError: pass
        log.append([time.time(), 'closed', int(m[1]), me])
if __name__ == '__main__': ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
