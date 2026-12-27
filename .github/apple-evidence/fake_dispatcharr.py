"""FORK-ONLY. Made-up Dispatcharr, loopback only: fake_dispatcharr.py <port> <channels>
Every fourth channel (1, 5, 9, ...) has a guide of one program an hour. The others have none, and as the real server
does, the guide grid makes up blocks of 4 hours for them, titled with the channel name. It has 20 movies and 6 TV shows of 3 seasons with 10 episodes each. /ctl/log lists the requests."""
import json, sys, time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT, C = int(sys.argv[1]), int(sys.argv[2])
log = {}
USER = {"id": 1, "username": "test", "email": "", "user_level": 10, "first_name": "", "last_name": "", "is_staff": True,
        "is_superuser": True, "custom_properties": {}, "channel_profiles": [], "api_key": "testkey"}
has_guide = lambda i: i % 4 == 1
uuid = lambda i: f"00000000-0000-4000-8000-{i:012d}"
iso = lambda t: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t))


def channel(i):
    g = has_guide(i)
    return {"id": i, "channel_number": float(i), "name": f"Channel {i}", "channel_group_id": 1, "tvg_id": f"g{i}" if g else None,
            "epg_data_id": i if g else None, "streams": [i], "uuid": uuid(i), "logo_id": None, "user_level": 0, "is_adult": False}


def when(v, default):
    try: return int(datetime.fromisoformat(v.replace('Z', '+00:00')).timestamp())
    except (AttributeError, ValueError): return default


def grid(a, b):
    out = []
    for i in range(1, C + 1):
        if has_guide(i):
            out += [{"id": i * 1000000 + t // 3600 % 1000000, "start_time": iso(t), "end_time": iso(t + 3600), "title": f"Program {t // 3600 % 24}",
                     "sub_title": None, "description": "Made-up test data.", "tvg_id": f"g{i}"} for t in range(a - a % 3600, b, 3600)]
        else:
            out += [{"id": f"dummy-standard-{i}-{t // 14400}", "start_time": iso(t), "end_time": iso(t + 14400), "title": f"Channel {i}", "sub_title": None,
                     "description": f"Channel {i} - made-up text for a channel without a guide.", "tvg_id": uuid(i)}
                    for t in range(a - a % 14400, b, 14400)]
    return out



def movie(g, k):
    i = g * 100000 + k
    return {"id": i, "uuid": uuid(i), "name": f"Movie {g:02d}-{k:04d}", "description": "Made-up test data.", "year": 1950 + i % 75, "rating": "5.0", "genre": "Drama",
            "duration_secs": 5400, "tmdb_id": None, "imdb_id": None, "logo": None, "custom_properties": None, "created_at": "2026-12-01T00:00:00Z"}


def page(q, rows): return {"count": len(rows), "next": None, "previous": None, "results": rows if q.get('page', '1') == '1' else []}
def show(i): return {"id": i, "uuid": f"00000000-0000-4000-a000-{i:012d}", "name": f"Show {i}", "description": "Made-up test data.", "year": 2001, "rating": "5.0", "genre": "Drama",
                     "tmdb_id": "999999001", "imdb_id": None, "logo": None, "custom_properties": {"youtube_trailer": "madeuptest1"}, "created_at": "2026-12-01T00:00:00Z"}
def episode(i, s, e):
    n = i * 1000 + s * 100 + e
    return {"id": n, "uuid": f"00000000-0000-4000-b000-{n:012d}", "name": f"Story {s}-{e}", "title": f"Story {s}-{e}", "season_number": s, "episode_number": e,
            "description": "Made-up test data.", "duration_secs": 2400, "custom_properties": None}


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
        if p == '/ctl/log': return self.send(200, log)
        log[p] = log.get(p, 0) + 1
        if p == '/api/core/version/': return self.send(200, {"version": "0.34.1", "timestamp": None})
        if p == '/api/accounts/users/me/': return self.send(200, USER)
        if p == '/api/channels/channels/':
            c = [channel(i) for i in range(1, C + 1)]
            return self.send(200, {"count": C, "next": None, "previous": None, "results": c} if 'page' in q or 'page_size' in q else c)
        if p == '/api/channels/groups/': return self.send(200, [{"id": 1, "name": "Test"}])
        if p == '/api/epg/grid/': return self.send(200, {"data": grid(when(q.get('start'), n - 3600), when(q.get('end'), n + 86400))})
        if p == '/api/epg/epgdata/': return self.send(200, [{"id": i, "tvg_id": f"g{i}", "name": f"Channel {i}", "epg_source": 1} for i in range(1, C + 1) if has_guide(i)])
        if p == '/api/vod/categories/':
            return self.send(200, [{"id": i, "name": n, "category_type": t, "m3u_accounts": [{"category": i, "m3u_account": 1, "enabled": True}]} for i, n, t in ((1, "Group 01", "movie"), (2, "Shows", "series"))])
        if p == '/api/vod/movies/': return self.send(200, page(q, [movie(1, k) for k in range(20)]))
        if p == '/api/vod/series/': return self.send(200, page(q, [show(i) for i in range(1, 7)]))
        if p == '/api/vod/episodes/': return self.send(200, page(q, [episode(int(q['series']), s, e) for s in (1, 2, 3) for e in range(1, 11)]))
        if p.startswith('/api/vod/series/'): return self.send(200, show(int(p.split('/')[4])) if p.endswith('/provider-info/') else [])
        if 'app-data' in p or p.startswith('/api/epg/programs/'): return self.send(404, {"detail": "Not found."})
        self.send(200, [])


ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
