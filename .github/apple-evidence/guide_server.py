"""FORK-ONLY. A made-up M3U playlist of 30 channels with a guide, loopback only: guide_server.py <port>. The path names the case:
/same: the ids agree. /case: they differ in upper and lower case only. /absent: the guide does not know the channels. /ctl/log lists the requests with the time."""
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT = int(sys.argv[1]); N = 30; log = []
def m3u(kind):
    return ('#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-id="{dict(same=f"chan{n}.test", case=f"Chan{n}.Test", absent=f"other{n}.test")[kind]}" tvg-chno="{n}" group-title="Test",Channel {n}\nhttp://127.0.0.1:{PORT}/live/{n}.ts\n' for n in range(1, N + 1))).encode()
def guide():
    t0 = int(time.time() // 1800 * 1800) - 3600; s = lambda t: time.strftime('%Y%m%d%H%M%S +0000', time.gmtime(t))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<tv>\n' + ''.join(f'<channel id="chan{n}.test"><display-name>Guide {n}</display-name></channel>\n' for n in range(1, N + 1)) +
            ''.join(f'<programme start="{s(t0 + k * 1800)}" stop="{s(t0 + k * 1800 + 1800)}" channel="chan{n}.test"><title>Program {k} on {n}</title><desc>{"Made up. " * 20}</desc></programme>\n' for n in range(1, N + 1) for k in range(96)) + '</tv>\n').encode()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split('?')[0]; k = p.strip('/').split('/')[0]
        if p == '/ctl/log': b = json.dumps(log).encode()
        elif p == '/ctl/reset': log.clear(); b = b'"ok"'
        elif k in ('same', 'case', 'absent'): b = m3u(k) if p.endswith('.m3u') else guide()
        else: b = b'ok'
        if k in ('same', 'case', 'absent') and self.command == 'GET': log.append([time.time(), 'playlist' if p.endswith('.m3u') else 'guide', len(b)])
        try: self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.command == 'GET' and self.wfile.write(b)
        except OSError: pass
    do_HEAD = do_GET
ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
