"""FORK-ONLY. Made-up Dispatcharr with catch-up, loopback only: skip_server.py <port>.
One channel, every program 30 minutes long. The archive is one clip that shows how far into the program the picture is. The first part ends after two minutes,
as from a provider that closes fast connections. What is asked for from 30 s on is good, or answered as /ctl/later?how=... says: good, 404, 502, or empty (200 with nothing in it).
/ctl/log lists with the time what happened, /ctl/reset starts over."""
import json, os, re, sys, threading, time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = int(sys.argv[1]); CLIP = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'clip.ts'), 'rb').read()
HALF = 1800; PART = 120; later = 'good'
now_start = 0; log = []; sessions = {}; asked = {}; opened = 0; lock = threading.Lock()
USER = {"id": 1, "username": "test", "email": "", "user_level": 10, "first_name": "", "last_name": "", "is_staff": True,
        "is_superuser": True, "custom_properties": {}, "channel_profiles": [], "api_key": "testkey"}
uuid = lambda i: f"00000000-0000-4000-8000-{i:012d}"
iso = lambda t: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t))
# The clip has a key frame every 2 s with the tables right before it.
KEYS = []; tables = 0
for i in range(0, len(CLIP), 188):
    pid = (CLIP[i + 1] & 31) << 8 | CLIP[i + 2]
    if pid == 0: tables = i
    if pid == 256 and CLIP[i + 1] & 64 and CLIP[i + 3] & 32 and CLIP[i + 4] and CLIP[i + 5] & 64: KEYS.append(tables)
KEYS.append(len(CLIP))


def reset():
    global now_start
    now_start = int(time.time()) // 60 * 60 - 180; log.clear(); asked.clear()


def note(what, **k): log.append({"t": round(time.time() - now_start, 1), "what": what, **k})


def channel(i):
    return {"id": i, "channel_number": float(i), "name": ["No Catch-up", "Good Archive", "Stopped Archive"][i - 1], "channel_group_id": 1, "tvg_id": f"g{i}",
            "epg_data_id": i, "streams": [i], "uuid": uuid(i), "logo_id": None, "user_level": 0, "is_adult": False,
            "is_catchup": i > 1, "catchup_days": 3 if i > 1 else 0}


def when(v, default):
    try: return int(datetime.fromisoformat(v.replace('Z', '+00:00')).timestamp())
    except (AttributeError, ValueError): return default


def grid(a, b):
    out = []
    for n in range(-12, 48):
        t = now_start + n * HALF; name = {-1: "Program Before", 0: "Program On Now"}.get(n, f"Program {n}")
        if t < b and t + HALF > a:
            out += [{"id": i * 1000 + n + 100, "start_time": iso(t), "end_time": iso(t + HALF), "title": name, "sub_title": None,
                     "description": "Made-up test data.", "tvg_id": f"g{i}"} for i in (1, 2, 3)]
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
    def do_DELETE(self): self.send(200, {})
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)); p = urlparse(self.path).path
        if p == '/api/catchup/sessions/':
            q = json.loads(body); start = when(q['start'], 0); i = int(q['channel_uuid'][-12:]); s = f's{len(sessions) + 1}'
            on = start >= now_start; begin = now_start if on else now_start - HALF
            sessions[s] = (i, start - begin, on); note('asks for', channel=i, program='on now' if on else 'before', at=start - begin, session=s)
            return self.send(201, {"session_id": s, "playback_url": f"/proxy/catchup/{uuid(i)}?session_id={s}"})
        self.send(200, {"access": "a.b.c", "refresh": "d.e.f"} if 'token' in p else {})
    do_PUT = do_PATCH = do_POST
    def play(self, s):
        global opened
        i, at, on = sessions[s]; first = at < 30
        with lock: opened += 1; n = opened
        a = min(int(at) // 2, len(KEYS) - 1); b = min((PART if first else HALF) // 2, len(KEYS) - 1)
        try:
            if not first and later in ('404', '502'):
                note(f'says {later}', session=s, at=at, open_connections=n); return self.send(int(later), {"detail": "Not found."})
            if not first and later == 'empty': b = a
            self.send_response(200); self.send_header('Content-Type', 'video/mp2t'); self.send_header('Connection', 'close'); self.end_headers(); self.close_connection = True
            self.wfile.write(CLIP[KEYS[a]:KEYS[b]]); note('sent' if a < b else 'sends nothing', session=s, of=a * 2, to=b * 2, open_connections=n)
        except OSError: note('left by the app', session=s, open_connections=n)
        finally:
            with lock: opened -= 1
    def do_GET(self):
        u = urlparse(self.path); p = u.path; q = {k: v[0] for k, v in parse_qs(u.query).items()}; n = int(time.time())
        if p == '/ctl/log': return self.send(200, log)
        if p == '/ctl/reset': reset(); return self.send(200, [])
        if p == '/ctl/later': globals()['later'] = q['how']; note('from now on ' + q['how']); return self.send(200, [])
        if p.startswith('/proxy/catchup/'): return self.play(q['session_id']) if q.get('session_id') in sessions else self.send(404, {})
        if p == '/api/core/version/': return self.send(200, {"version": "0.34.1", "timestamp": None})
        if p == '/api/accounts/users/me/': return self.send(200, USER)
        if p == '/api/channels/channels/':
            c = [channel(i) for i in (1, 2, 3)]
            return self.send(200, {"count": 3, "next": None, "previous": None, "results": c} if 'page' in q or 'page_size' in q else c)
        if p == '/api/channels/groups/': return self.send(200, [{"id": 1, "name": "Test"}])
        if p == '/api/epg/grid/': return self.send(200, {"data": grid(when(q.get('start'), n - 3600), when(q.get('end'), n + 86400))})
        if p == '/api/epg/epgdata/': return self.send(200, [{"id": i, "tvg_id": f"g{i}", "name": channel(i)["name"], "epg_source": 1} for i in (1, 2, 3)])
        if 'app-data' in p or p.startswith('/api/epg/programs/') or p.startswith('/proxy/'): return self.send(404, {"detail": "Not found."})
        self.send(200, [])


reset(); ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
