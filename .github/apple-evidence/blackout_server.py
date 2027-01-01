"""FORK-ONLY. Made-up Dispatcharr, loopback only: blackout_server.py <port>. The account is an ordinary viewer, not an admin.
Channel 5: the same notice on streams 1 and 2, a program on 3. Channel 6: that notice on both. Channel 7: two different notices, then a program.
Channel 8: a program on both. The channel's own address plays its first stream; /proxy/ts/stream/<stream hash> plays one stream.
/ctl/log lists, with the time, which streams were opened and closed and every try to switch the shared channel; /ctl/reset starts over."""
import json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
PORT = int(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__))
TS = {k: open(f'{here}/{k}.ts', 'rb').read() for k in ('notice1', 'notice2', 'program')}; LENGTH = 300
FEEDS = {5: ('notice1', 'notice1', 'program'), 6: ('notice1', 'notice1'), 7: ('notice1', 'notice2', 'program'), 8: ('program', 'program'), 9: ('notice1', 'program', 'program')}
REFUSE = {}; CUT = {}
log = []; lock = threading.Lock(); number = 0
USER = {"id": 1, "username": "test", "email": "", "user_level": 1, "first_name": "", "last_name": "", "is_staff": False, "is_superuser": False, "custom_properties": {}, "channel_profiles": [], "api_key": "testkey"}
streams = lambda i: [{"id": i * 100 + k, "name": f"Feed {k}", "m3u_account": 1, "stream_hash": f"feed{i * 100 + k:060d}", "stream_stats": None} for k in range(1, len(FEEDS[i]) + 1)]
channel = lambda i: {"id": i, "channel_number": float(i), "name": f"Channel {i}", "channel_group_id": 1, "tvg_id": None, "epg_data_id": None, "streams": [s["id"] for s in streams(i)],
                     "uuid": f"00000000-0000-4000-8000-{i:012d}", "logo_id": None, "user_level": 0, "is_adult": False}
def note(*x):
    with lock: log.append([time.time(), *x])
class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, o, code=200):
        b = json.dumps(o).encode()
        try: self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        except OSError: self.close_connection = True
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length') or 0)); p = urlparse(self.path).path
        if 'change_stream' in p: note('change_stream', p); return self.send({"detail": "You do not have permission to perform this action."}, 403)
        self.send({"access": "a.b.c", "refresh": "d.e.f"} if 'token' in p else [])
    do_PUT = do_PATCH = do_POST
    def do_GET(self):
        u = urlparse(self.path); p = u.path; q = parse_qs(u.query)
        if p == '/ctl/log': return self.send(log)
        if p == '/ctl/reset': log.clear(); REFUSE.clear(); CUT.clear(); return self.send('ok')
        # /ctl/stop?n=503&how=closed&s=30 ends stream 3 of channel 5 for whoever plays it; with "closed" it is refused for s seconds, with "quiet" it stays open and sends nothing.
        if p == '/ctl/stop':
            n = int(q['n'][0]); how = q['how'][0]; until = time.time() + int(q['s'][0]); CUT[n] = (time.time(), how, until); note('stopped', n, how)
            if how == 'closed': REFUSE[n] = until
            return self.send('ok')
        if p == '/api/core/version/': return self.send({"version": "0.34.1", "timestamp": None})
        if p == '/api/accounts/users/me/': return self.send(USER)
        m = re.match(r'/api/channels/channels/(\d+)/streams/', p)
        if m: return self.send(streams(int(m[1])))
        if p == '/api/channels/channels/':
            c = [channel(i) for i in FEEDS]; return self.send({"count": len(c), "next": None, "previous": None, "results": c} if 'page' in q or 'page_size' in q else c)
        if p == '/api/channels/groups/': return self.send([{"id": 1, "name": "Test"}])
        if p == '/api/epg/grid/': return self.send({"data": []})
        if p.startswith('/proxy/ts/status'): return self.send({"detail": "You do not have permission to perform this action."}, 403)
        m = re.match(r'/proxy/ts/stream/feed0*(\d+)/?$', p)
        if m and time.time() < REFUSE.get(int(m[1]), 0): note('refused', int(m[1])); return self.send({"error": "Failed to connect to the stream"}, 502)
        if m: return self.stream(int(m[1]) // 100, int(m[1]) % 100, 'by its hash')
        m = re.match(r'/proxy/ts/stream/[0-9a-f-]*-0*(\d+)/?$', p)
        if m: return self.stream(int(m[1]), 1, 'the channel')
        if 'app-data' in p or p.startswith('/api/epg/programs/'): return self.send({"detail": "Not found."}, 404)
        self.send([])
    def stream(self, i, k, how):
        global number
        with lock: number += 1; n = number
        what = FEEDS[i][k - 1]; data = TS[what]; rate = len(data) / LENGTH
        note('open', n, i, k, what, how); self.close_connection = True; t0 = time.time(); sent = 0; self.connection.settimeout(20)
        try:
            self.send_response(200); self.send_header('Content-Type', 'video/mp2t'); self.send_header('Connection', 'close'); self.end_headers()
            while sent < len(data):
                c = CUT.get(i * 100 + k) if how == 'by its hash' else None
                if c and c[1] == 'closed' and t0 < c[0]: break
                if c and c[1] == 'quiet' and time.time() < c[2]:
                    self.connection.settimeout(0.5)
                    try:
                        if not self.connection.recv(1): break
                    except TimeoutError: pass
                    self.connection.settimeout(20); continue
                due = min(len(data), int((time.time() - t0 + 6) * rate) // 188 * 188)   # 6 s ahead, as a server with a buffer
                if due > sent: self.wfile.write(data[sent:due]); self.wfile.flush(); sent = due
                time.sleep(0.1)
        except OSError: pass
        note('closed', n, i, k)
ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
