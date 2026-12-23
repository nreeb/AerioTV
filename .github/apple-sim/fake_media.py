#!/usr/bin/env python3
"""FORK-ONLY (Apple Simulation). A fake Plex and Seerr for simulator runs.

Three tiny servers, all made-up data, no network needed:
  --plextv PORT  plex.tv account + resources + discover (watchlist, search), and
                 TMDB-style poster images under /tmdb/t/p/<size>/<path>
  --pms PORT     a Plex Media Server: libraries, items, On Deck, episodes, posters
  --seerr PORT   a Seerr (Overseerr/Jellyseerr) API under /api/v1

The app is pointed at them by launch arguments that the CI-only hooks read
(see inject_hooks.py). Every request is logged to stdout so a run shows exactly
what the app asked for; anything unknown gets a 404 and a "MISS" log line.

Usage: fake_media.py --plextv 8091 --pms 8092 --seerr 8093 [--host 127.0.0.1]
"""
import argparse
import json
import struct
import sys
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

NOW = int(time.time())
DAY = 86400

# ---------------------------------------------------------------- catalog
# Made-up titles. tmdb ids 900xxx are fake. "plex" = on the Plex server;
# "seerr" = Seerr media status (1 unknown, 2 pending, 3 processing,
# 4 partially available, 5 available).
MOVIES = [
    dict(id=900101, title="The Harbour Light", year=2021, plex=True, seerr=5, genre="Drama"),
    dict(id=900102, title="Northern Static", year=2023, plex=True, seerr=5, genre="Thriller"),
    dict(id=900103, title="A Very Snowy Holiday", year=2019, plex=True, seerr=5, genre="Holiday"),
    dict(id=900104, title="Paper Planets", year=2024, plex=True, seerr=5, genre="Family"),
    dict(id=900105, title="Last Train to Lakeside", year=2018, plex=True, seerr=5, genre="Mystery"),
    dict(id=900106, title="Midnight Rink", year=2022, plex=True, seerr=5, genre="Sports"),
    dict(id=900107, title="The Long Weekend", year=2020, plex=True, seerr=5, genre="Comedy"),
    dict(id=900108, title="Signal and Noise", year=2025, plex=True, seerr=5, genre="Sci-Fi"),
    dict(id=900109, title="Copper Canyon", year=2017, plex=False, seerr=1, genre="Western"),
    dict(id=900110, title="Glass Orchard", year=2026, plex=False, seerr=2, genre="Drama"),
    dict(id=900111, title="Orbit Below", year=2026, plex=False, seerr=3, genre="Sci-Fi",
         download=True),
    dict(id=900112, title="The Quiet Season", year=2025, plex=False, seerr=1, genre="Romance"),
    dict(id=900113, title="Ten Below Zero", year=2024, plex=False, seerr=1, genre="Action"),
    dict(id=900114, title="Gingerbread Street", year=2023, plex=False, seerr=1, genre="Holiday"),
    dict(id=900115, title="Coming Soon: Ember", year=2027, plex=False, seerr=1, genre="Fantasy",
         upcoming=True),
    dict(id=900116, title="Coming Soon: Tidewater", year=2027, plex=False, seerr=1, genre="Drama",
         upcoming=True),
]
SHOWS = [
    dict(id=900201, title="Prairie Doctors", year=2019, plex=True, seerr=5, seasons=3),
    dict(id=900202, title="Rink Rats", year=2022, plex=True, seerr=4, seasons=2),
    dict(id=900203, title="Kitchen Rescue", year=2021, plex=True, seerr=5, seasons=2),
    dict(id=900204, title="The Lighthouse Files", year=2024, plex=True, seerr=5, seasons=1,
         next_episode=True),
    dict(id=900205, title="Frontier Radio", year=2025, plex=False, seerr=2, seasons=1),
    dict(id=900206, title="Night Shift North", year=2023, plex=False, seerr=1, seasons=4),
    dict(id=900207, title="Snow Day Club", year=2026, plex=False, seerr=1, seasons=1, upcoming=True),
]
MOVIE_SECTION, SHOW_SECTION = "1", "2"


def movie_key(m):
    return str(m["id"] - 900000)            # 101, 102, ...


def show_key(s):
    return str(s["id"] - 900000)            # 201, 202, ...


def episode_key(s, season, ep):
    return f"{show_key(s)}{season:02d}{ep:02d}"


EPISODES_PER_SEASON = 6

# ---------------------------------------------------------------- posters
PALETTE = [(0x1f, 0x4e, 0x79), (0x7a, 0x1f, 0x3d), (0x2e, 0x6b, 0x3a), (0x6b, 0x4b, 0x1f),
           (0x3d, 0x2e, 0x6b), (0x1f, 0x6b, 0x6b), (0x6b, 0x1f, 0x1f), (0x44, 0x44, 0x55)]
_png_cache = {}


def poster_png(seed, w=300, h=450):
    """A vertical-gradient poster with a lighter band, distinct per seed. Pure stdlib."""
    key = (seed % 997, w, h)
    if key in _png_cache:
        return _png_cache[key]
    r0, g0, b0 = PALETTE[seed % len(PALETTE)]
    band_top, band_bottom = int(h * 0.62), int(h * 0.78)
    rows = []
    for y in range(h):
        f = 0.55 + 0.9 * y / h
        if band_top <= y < band_bottom:
            f += 0.6
        px = bytes((min(255, int(r0 * f)), min(255, int(g0 * f)), min(255, int(b0 * f))))
        rows.append(b"\x00" + px * w)
    raw = b"".join(rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    _png_cache[key] = png
    return png


def seed_of(text):
    return sum(ord(c) * (i + 1) for i, c in enumerate(text))

# ---------------------------------------------------------------- Plex shapes


def plex_movie(m, pms=True):
    k = movie_key(m)
    o = {"ratingKey": k, "key": f"/library/metadata/{k}", "type": "movie", "title": m["title"],
         "year": m["year"], "summary": f"{m['title']} is made-up test data ({m['genre']}).",
         "thumb": f"/library/metadata/{k}/thumb/1", "duration": 6_000_000 + int(k) * 10_000,
         "addedAt": NOW - int(k) * DAY // 3, "Guid": [{"id": f"tmdb://{m['id']}"}],
         "Genre": [{"tag": m["genre"]}]}
    if pms:
        o["Media"] = [{"Part": [{"key": f"/library/parts/{k}/file.mp4"}]}]
        if k in ("102", "105"):
            o["viewOffset"] = 1_800_000
            o["lastViewedAt"] = NOW - DAY
        if k == "101":
            o["viewCount"] = 1
            o["lastViewedAt"] = NOW - 3 * DAY
    return o


def plex_show(s):
    k = show_key(s)
    return {"ratingKey": k, "key": f"/library/metadata/{k}/children", "type": "show", "title": s["title"],
            "year": s["year"], "summary": f"{s['title']} is a made-up test show.",
            "thumb": f"/library/metadata/{k}/thumb/1", "addedAt": NOW - int(k) * DAY // 5,
            "childCount": s["seasons"], "Guid": [{"id": f"tmdb://{s['id']}"}]}


def plex_episode(s, season, ep):
    k = episode_key(s, season, ep)
    o = {"ratingKey": k, "type": "episode", "title": f"Episode {ep}", "index": ep, "parentIndex": season,
         "year": s["year"] + season - 1, "summary": f"Season {season}, episode {ep} of {s['title']}.",
         "thumb": f"/library/metadata/{k}/thumb/1", "duration": 2_700_000,
         "addedAt": NOW - (s["seasons"] - season) * 30 * DAY - (EPISODES_PER_SEASON - ep) * 7 * DAY,
         "grandparentRatingKey": show_key(s), "grandparentTitle": s["title"],
         "grandparentThumb": f"/library/metadata/{show_key(s)}/thumb/1",
         "Media": [{"Part": [{"key": f"/library/parts/{k}/file.mp4"}]}]}
    if s["id"] == 900201 and season == 1:
        o["viewCount"] = 1
        o["lastViewedAt"] = NOW - (10 - ep) * DAY
    if s["id"] == 900201 and season == 2 and ep == 1:
        o["viewOffset"] = 900_000
        o["lastViewedAt"] = NOW - DAY // 2
    return o


def all_episodes(s):
    return [plex_episode(s, se, ep) for se in range(1, s["seasons"] + 1) for ep in range(1, EPISODES_PER_SEASON + 1)]


def container(items=None, **extra):
    mc = {"size": len(items or []), **extra}
    if items is not None:
        mc["Metadata"] = items
    return {"MediaContainer": mc}


def paged(items, q):
    start = int(q.get("X-Plex-Container-Start", ["0"])[0])
    size = int(q.get("X-Plex-Container-Size", ["50"])[0])
    return container(items[start:start + size], totalSize=len(items), offset=start)


def pms_route(path, q):
    on_plex_movies = [m for m in MOVIES if m["plex"]]
    on_plex_shows = [s for s in SHOWS if s["plex"]]
    if path in ("", "/"):
        return {"MediaContainer": {"friendlyName": "Test Plex", "myPlexSubscription": True,
                                   "machineIdentifier": "mock-server", "version": "1.41.0"}}
    if path == "/library/sections":
        return {"MediaContainer": {"Directory": [
            {"key": MOVIE_SECTION, "type": "movie", "title": "Movies"},
            {"key": SHOW_SECTION, "type": "show", "title": "TV Shows"}]}}
    parts = path.strip("/").split("/")
    if parts[:2] == ["library", "sections"] and len(parts) >= 4:
        sec, what = parts[2], parts[3]
        if sec == MOVIE_SECTION:
            items = sorted((plex_movie(m) for m in on_plex_movies), key=lambda o: o["title"])
            if what == "recentlyAdded":
                items = sorted(items, key=lambda o: -o["addedAt"])
            return paged(items, q)
        if sec == SHOW_SECTION:
            if q.get("type") == ["4"]:
                eps = [e for s in on_plex_shows for e in all_episodes(s)]
                return paged(sorted(eps, key=lambda o: -o["addedAt"]), q)
            items = sorted((plex_show(s) for s in on_plex_shows), key=lambda o: o["title"])
            if what == "recentlyAdded":
                items = sorted(items, key=lambda o: -o["addedAt"])
            return paged(items, q)
    if path == "/library/onDeck":
        deck = [plex_movie(m) for m in on_plex_movies if movie_key(m) in ("102", "105")]
        deck.append(plex_episode(SHOWS[0], 2, 1))
        return paged(deck, q)
    if parts[:2] == ["library", "metadata"] and len(parts) >= 3:
        k = parts[2]
        if len(parts) >= 4 and parts[3] in ("allLeaves", "children"):
            show = next((s for s in on_plex_shows if show_key(s) == k), None)
            return container(all_episodes(show) if show else [])
        for m in on_plex_movies:
            if movie_key(m) == k:
                return container([plex_movie(m)])
        for s in on_plex_shows:
            if show_key(s) == k:
                return container([plex_show(s)])
            for e in all_episodes(s):
                if e["ratingKey"] == k:
                    e = dict(e)
                    e["Marker"] = [{"type": "intro", "startTimeOffset": 5_000, "endTimeOffset": 65_000}]
                    return container([e])
        return None
    if path in ("/:/timeline", "/:/scrobble", "/:/unscrobble"):
        return {}
    return None

# ---------------------------------------------------------------- plex.tv / discover


def discover_meta(t, is_movie):
    return {"ratingKey": f"d{t['id']}", "guid": f"plex://{'movie' if is_movie else 'show'}/d{t['id']}",
            "type": "movie" if is_movie else "show", "title": t["title"], "year": t["year"],
            "thumb": f"/tmdb/t/p/w342/poster-{t['id']}.png", "Guid": [{"id": f"tmdb://{t['id']}"}]}


WATCHLIST = [(MOVIES[9], True), (MOVIES[11], True), (SHOWS[5], False), (MOVIES[2], True)]


def plextv_route(path, q, method, pms_uri):
    if path == "/api/v2/user":
        return {"id": 1, "uuid": "mock-user", "username": "testuser", "title": "Test Account",
                "friendlyName": "Test Account", "subscription": {"active": True}}
    if path == "/api/v2/resources":
        return [{"name": "Test Plex", "provides": "server", "clientIdentifier": "mock-server",
                 "owned": True, "accessToken": "mock-server-token",
                 "connections": [{"uri": pms_uri, "local": True, "relay": False}]}]
    if path == "/api/v2/pins" and method == "POST":
        return {"id": 4242, "code": "MOCK"}
    if path.startswith("/api/v2/pins/"):
        return {"id": 4242, "code": "MOCK", "authToken": "mock-account-token"}
    if path == "/library/sections/watchlist/all":
        return container([discover_meta(t, mv) for t, mv in WATCHLIST])
    if path == "/library/search":
        query = q.get("query", [""])[0].lower()
        hits = [discover_meta(m, True) for m in MOVIES if query in m["title"].lower()] + \
               [discover_meta(s, False) for s in SHOWS if query in s["title"].lower()]
        return {"MediaContainer": {"SearchResults": [{"SearchResult": [{"Metadata": h} for h in hits],
                                                      "Metadata": hits}]}}
    if path.startswith("/actions/"):
        return {}
    return None

# ---------------------------------------------------------------- Seerr shapes


def seerr_media_info(t, is_movie):
    st = t["seerr"]
    if st == 1:
        return None
    info = {"id": t["id"] - 800000, "tmdbId": t["id"], "mediaType": "movie" if is_movie else "tv", "status": st}
    if t.get("download"):
        eta = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(NOW + 2 * 3600))
        info["downloadStatus"] = [{"size": 4_000_000_000, "sizeLeft": 1_500_000_000,
                                   "estimatedCompletionTime": eta, "status": "downloading",
                                   "title": t["title"]}]
    if not is_movie:
        n = t["seasons"]
        if st == 4:
            info["seasons"] = [{"seasonNumber": i, "status": 5 if i < n else 2} for i in range(1, n + 1)]
            info["requests"] = [{"status": 2, "seasons": [{"seasonNumber": n}]}]
        else:
            info["seasons"] = [{"seasonNumber": i, "status": st} for i in range(1, n + 1)]
    return info


def seerr_result(t, is_movie):
    o = {"id": t["id"], "mediaType": "movie" if is_movie else "tv",
         "posterPath": f"/poster-{t['id']}.png", "backdropPath": f"/backdrop-{t['id']}.png",
         "overview": f"{t['title']} is made-up test data for simulator screenshots.",
         "voteAverage": round(5.5 + (t["id"] % 40) / 10, 1), "popularity": 100 - t["id"] % 50}
    if is_movie:
        o["title"] = t["title"]
        o["releaseDate"] = f"{t['year']}-0{1 + t['id'] % 9}-15"
    else:
        o["name"] = t["title"]
        o["firstAirDate"] = f"{t['year']}-0{1 + t['id'] % 9}-01"
    info = seerr_media_info(t, is_movie)
    if info:
        o["mediaInfo"] = info
    return o


def seerr_page(results, page=1):
    return {"page": page, "totalPages": 1, "totalResults": len(results), "results": results}


def seerr_detail(t, is_movie):
    o = seerr_result(t, is_movie)
    if not is_movie:
        o["seasons"] = [{"seasonNumber": 0, "name": "Specials"}] + \
            [{"seasonNumber": i, "name": f"Season {i}", "episodeCount": EPISODES_PER_SEASON}
             for i in range(1, t["seasons"] + 1)]
        if t.get("next_episode"):
            o["nextEpisodeToAir"] = {"airDate": time.strftime("%Y-%m-%d", time.gmtime(NOW + 4 * DAY)),
                                     "seasonNumber": t["seasons"], "episodeNumber": 3}
    return o


REQUESTS = []          # POSTed during the run


def seerr_route(path, q, method, body):
    p = path[len("/api/v1"):] if path.startswith("/api/v1") else None
    if p is None:
        return None
    movies = [seerr_result(m, True) for m in MOVIES if not m.get("upcoming")]
    shows = [seerr_result(s, False) for s in SHOWS if not s.get("upcoming")]
    if p == "/status":
        return {"version": "2.0.0-mock", "commitTag": "mock"}
    if p == "/auth/me":
        return {"id": 1, "displayName": "Test Account", "permissions": 2}
    if p == "/discover/trending":
        mixed = [x for pair in zip(movies, shows) for x in pair] + movies[len(shows):]
        return seerr_page(mixed)
    if p == "/discover/movies" or p.startswith("/discover/movies/studio/"):
        return seerr_page(movies)
    if p == "/discover/tv" or p.startswith("/discover/tv/network/"):
        return seerr_page(shows)
    if p == "/discover/movies/upcoming":
        return seerr_page([seerr_result(m, True) for m in MOVIES if m.get("upcoming")] + movies[-3:])
    if p == "/discover/tv/upcoming":
        return seerr_page([seerr_result(s, False) for s in SHOWS if s.get("upcoming")] + shows[-2:])
    if p == "/search":
        query = q.get("query", [""])[0].lower()
        return seerr_page([r for r in movies + shows if query in (r.get("title") or r.get("name")).lower()])
    if p in ("/search/keyword", "/search/company"):
        name = q.get("query", [""])[0]
        return {"page": 1, "totalPages": 1, "results": [{"id": 7000 + len(name), "name": name}]}
    for kind, table, is_movie in (("movie", MOVIES, True), ("tv", SHOWS, False)):
        if p.startswith(f"/{kind}/"):
            rest = p.split("/")[2:]
            t = next((x for x in table if str(x["id"]) == rest[0]), None)
            if t is None:
                return None
            if len(rest) > 1 and rest[1] in ("recommendations", "similar"):
                pool = movies if is_movie else shows
                return seerr_page([r for r in pool if r["id"] != t["id"]][:8])
            return seerr_detail(t, is_movie)
    if p == "/request" and method == "GET":
        base = [
            {"id": 1, "type": "movie", "status": 2, "media": seerr_media_info(MOVIES[9], True), "seasons": []},
            {"id": 2, "type": "movie", "status": 2, "media": seerr_media_info(MOVIES[10], True), "seasons": []},
            {"id": 3, "type": "tv", "status": 2, "media": seerr_media_info(SHOWS[4], False),
             "seasons": [{"seasonNumber": 1, "status": 2}]},
            {"id": 4, "type": "tv", "status": 2, "media": seerr_media_info(SHOWS[1], False),
             "seasons": [{"seasonNumber": 1, "status": 5}, {"seasonNumber": 2, "status": 2}]},
        ]
        return {"pageInfo": {"pages": 1, "page": 1, "results": len(base) + len(REQUESTS)},
                "results": base + REQUESTS}
    if p == "/request" and method == "POST":
        try:
            req = json.loads(body or b"{}")
        except ValueError:
            req = {}
        REQUESTS.append({"id": 100 + len(REQUESTS), "type": req.get("mediaType"), "status": 2,
                         "media": {"tmdbId": req.get("mediaId"), "mediaType": req.get("mediaType"), "status": 2},
                         "seasons": []})
        return 201, {"id": 100 + len(REQUESTS)}
    return None

# ---------------------------------------------------------------- HTTP plumbing


def make_handler(name, route):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            pass

        def _send(self, status, body, ctype="application/json", extra=None):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _handle(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            try:
                status, payload, ctype, extra = route(u.path, q, self.command, body)
            except Exception as e:                      # keep serving; show the bug in the log
                print(f"[{name}] ERROR {self.command} {self.path}: {e!r}", flush=True)
                status, payload, ctype, extra = 500, {"error": str(e)}, "application/json", None
            tag = "MISS" if status == 404 else status
            print(f"[{name}] {tag} {self.command} {self.path}", flush=True)
            self._send(status, payload, ctype, extra)

        do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = _handle
    return H


def wrap_json(fn):
    def route(path, q, method, body):
        r = fn(path, q, method, body)
        if r is None:
            return 404, {"error": "not mocked"}, "application/json", None
        if isinstance(r, tuple):
            return r[0], r[1], "application/json", None
        return 200, r, "application/json", None
    return route


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--plextv", type=int, default=8091)
    ap.add_argument("--pms", type=int, default=8092)
    ap.add_argument("--seerr", type=int, default=8093)
    a = ap.parse_args()
    pms_uri = f"http://{a.host}:{a.pms}"

    def plextv(path, q, method, body):
        if path.startswith("/tmdb/"):
            return 200, poster_png(seed_of(path)), "image/png", None
        return wrap_json(lambda p, qq, m, b: plextv_route(p, qq, m, pms_uri))(path, q, method, body)

    def pms(path, q, method, body):
        if path.startswith("/photo/") or "/thumb" in path or "/art" in path:
            src = q.get("url", [path])[0]
            return 200, poster_png(seed_of(src)), "image/png", None
        if path.startswith("/library/parts/") or path.startswith("/video/"):
            return 404, {"error": "no media files in the mock"}, "application/json", None
        return wrap_json(lambda p, qq, m, b: pms_route(p, qq))(path, q, method, body)

    def seerr(path, q, method, body):
        if path == "/api/v1/auth/plex" and method == "POST":
            return (200, {"id": 1, "displayName": "Test Account"}, "application/json",
                    {"Set-Cookie": "connect.sid=s%3Amock-session; Path=/; HttpOnly"})
        return wrap_json(seerr_route)(path, q, method, body)

    servers = [("plex.tv", a.plextv, plextv), ("pms", a.pms, pms), ("seerr", a.seerr, seerr)]
    for name, port, route in servers:
        srv = ThreadingHTTPServer((a.host, port), make_handler(name, route))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        print(f"[{name}] listening on http://{a.host}:{port}", flush=True)
    print(f"catalog: {len(MOVIES)} movies, {len(SHOWS)} shows "
          f"({sum(m['plex'] for m in MOVIES)} + {sum(s['plex'] for s in SHOWS)} on Plex)", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
