"""FORK-ONLY. Made-up Dispatcharr, loopback only: history_server.py <port> <channels>
Every channel has one program an hour, 14 days back and 14 days ahead; every other channel has 14 days of catch-up. /ctl/log gives the days asked for, counted from today, /ctl/reset empties that."""
import json, sys, time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT, C = int(sys.argv[1]), int(sys.argv[2])
log = {}; days = []
T0 = int(time.time()) // 86400 * 86400
USER = {"id": 1, "username": "test", "email": "", "user_level": 10, "first_name": "", "last_name": "", "is_staff": True,
        "is_superuser": True, "custom_properties": {}, "channel_profiles": [], "api_key": "testkey"}
has_guide = lambda i: True
uuid = lambda i: f"00000000-0000-4000-8000-{i:012d}"
iso = lambda t: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t))


def channel(i):
    g = has_guide(i)
    return {"id": i, "channel_number": float(i), "name": f"Channel {i}", "channel_group_id": 1, "tvg_id": f"g{i}" if g else None,
            "epg_data_id": i if g else None, "streams": [i], "uuid": uuid(i), "logo_id": None, "user_level": 0, "is_adult": False,
            "is_catchup": i % 2 == 0, "catchup_days": 14 if i % 2 == 0 else 0}


def when(v, default):
    try: return int(datetime.fromisoformat(v.replace('Z', '+00:00')).timestamp())
    except (AttributeError, ValueError): return default


def grid(a, b):
    out = []; a = max(a, T0 - 14 * 86400); b = min(b, T0 + 14 * 86400)
    for i in range(1, C + 1):
        if has_guide(i):
            out += [{"id": i * 1000000 + t // 3600 % 1000000, "start_time": iso(t), "end_time": iso(t + 3600), "title": f"Program {t // 3600 % 24}",
                     "sub_title": None, "description": "Made-up test data.", "tvg_id": f"g{i}"} for t in range(a - a % 3600, b, 3600)]
        else:
            out += [{"id": f"dummy-standard-{i}-{t // 14400}", "start_time": iso(t), "end_time": iso(t + 14400), "title": f"Channel {i}", "sub_title": None,
                     "description": f"Channel {i} - made-up text for a channel without a guide.", "tvg_id": uuid(i)}
                    for t in range(a - a % 14400, b, 14400)]
    return out


class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, code, o):
        b = json.dumps(o).encode()
        try:
            self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers()
            if self.command != 'HEAD': self.wfile.write(b)
        except OSError: self.close_connection = True
    def do_HEAD(self): self.do_GET()
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length') or 0)); p = urlparse(self.path).path; log['POST ' + p] = log.get('POST ' + p, 0) + 1
        self.send(200, {"access": "a.b.c", "refresh": "d.e.f"} if 'token' in p else [])
    do_PUT = do_PATCH = do_POST
    def do_GET(self):
        u = urlparse(self.path); p = u.path; q = {k: v[0] for k, v in parse_qs(u.query).items()}; n = int(time.time())
        if p == '/ctl/log': return self.send(200, days)
        if p == '/ctl/reset': days.clear(); return self.send(200, [])
        if p == '/api/epg/grid/' and self.command == 'GET' and 'start' in q: days.append((when(q['start'], n) - T0) // 86400)
        log[p] = log.get(p, 0) + 1
        if p == '/api/core/version/': return self.send(200, {"version": "0.34.1", "timestamp": None})
        if p == '/api/accounts/users/me/': return self.send(200, USER)
        if p == '/api/channels/channels/':
            c = [channel(i) for i in range(1, C + 1)]
            return self.send(200, {"count": C, "next": None, "previous": None, "results": c} if 'page' in q or 'page_size' in q else c)
        if p == '/api/channels/groups/': return self.send(200, [{"id": 1, "name": "Test"}])
        if p == '/api/epg/grid/': return self.send(200, {"data": grid(when(q.get('start'), n - 3600), when(q.get('end'), n + 86400))})
        if p == '/api/epg/epgdata/': return self.send(200, [{"id": i, "tvg_id": f"g{i}", "name": f"Channel {i}", "epg_source": 1} for i in range(1, C + 1) if has_guide(i)])
        if 'app-data' in p or p.startswith('/api/epg/programs/'): return self.send(404, {"detail": "Not found."})
        self.send(200, [])


ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
