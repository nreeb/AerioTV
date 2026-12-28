"""FORK-ONLY. Made-up Dispatcharr, loopback only: walk_server.py <port>. Two channels with three streams each.
Channel 1 opens but sends nothing until change_stream is called for it. Channel 2 sends a test picture. The status read takes 2 s.
/ctl/log lists, with the time, what was asked about each channel; /ctl/reset starts over."""
import glob, json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
PORT = int(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__)); SEG = [open(f, 'rb').read() for f in sorted(glob.glob(here + '/hls/s*.ts'))]
log = []; switched = set(); lock = threading.Lock()
uuid = lambda i: f"00000000-0000-4000-8000-{i:012d}"
USER = {"id": 1, "username": "test", "email": "", "user_level": 10, "first_name": "", "last_name": "", "is_staff": True, "is_superuser": True, "custom_properties": {}, "channel_profiles": [], "api_key": "testkey"}
streams = lambda i: [{"id": i * 100 + k, "name": f"Stream {k}", "m3u_account": 1, "stream_stats": None} for k in (1, 2, 3)]
channel = lambda i: {"id": i, "channel_number": float(i), "name": f"Channel {i}", "channel_group_id": 1, "tvg_id": None, "epg_data_id": None, "streams": [i * 100 + k for k in (1, 2, 3)],
                     "uuid": uuid(i), "logo_id": None, "user_level": 0, "is_adult": False}
def note(what, i):
    with lock: log.append([time.time(), what, i])
class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, o, code=200):
        b = json.dumps(o).encode()
        try: self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        except OSError: self.close_connection = True
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length') or 0)); p = urlparse(self.path).path; m = re.match(r'/proxy/ts/change_stream/.*?(\d+)/?$', p)
        if m: i = int(m[1].lstrip('0')); note('change_stream', i); switched.add(i); return self.send({"message": "ok", "url": f"http://127.0.0.1:{PORT}/up/{i}", "owner": True})
        self.send({"access": "a.b.c", "refresh": "d.e.f"} if 'token' in p else [])
    do_PUT = do_PATCH = do_POST
    def do_GET(self):
        u = urlparse(self.path); p = u.path; q = parse_qs(u.query)
        if p == '/ctl/log': return self.send(log)
        if p == '/ctl/reset': log.clear(); switched.clear(); return self.send('ok')
        if p == '/api/core/version/': return self.send({"version": "0.34.1", "timestamp": None})
        if p == '/api/accounts/users/me/': return self.send(USER)
        m = re.match(r'/api/channels/channels/(\d+)/streams/', p)
        if m: note('streams', int(m[1])); return self.send(streams(int(m[1])))
        if p == '/api/channels/channels/':
            c = [channel(1), channel(2)]; return self.send({"count": 2, "next": None, "previous": None, "results": c} if 'page' in q or 'page_size' in q else c)
        if p == '/api/channels/groups/': return self.send([{"id": 1, "name": "Test"}])
        if p == '/api/epg/grid/': return self.send({"data": []})
        m = re.match(r'/proxy/ts/status/.*?(\d+)/?$', p)
        if m: i = int(m[1].lstrip('0')); note('status', i); time.sleep(2); return self.send({"url": f"http://127.0.0.1:{PORT}/up/{i}", "stream_id": i * 100 + 1})
        if p.rstrip('/') == '/proxy/ts/status': return self.send({"channels": [], "count": 0})
        m = re.match(r'/proxy/ts/stream/.*?(\d+)/?$', p)
        if m: return self.stream(int(m[1].lstrip('0')))
        if 'app-data' in p or p.startswith('/api/epg/programs/'): return self.send({"detail": "Not found."}, 404)
        self.send([])
    def stream(self, i):
        note('open', i); self.send_response(200); self.send_header('Content-Type', 'video/mp2t'); self.send_header('Connection', 'close'); self.end_headers(); self.close_connection = True
        try:
            while i == 1 and i not in switched: time.sleep(0.2)
            note('sends', i); k = 0; t0 = time.time()
            while True:
                b = SEG[k % len(SEG)]
                for n in range(8): self.wfile.write(b[len(b) * n // 8:len(b) * (n + 1) // 8]); time.sleep(max(0, t0 + k * 4 + n / 2 - 3 - time.time()))
                k += 1
        except OSError: note('closed', i)
ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
