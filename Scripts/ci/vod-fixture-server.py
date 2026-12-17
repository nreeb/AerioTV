#!/usr/bin/env python3
"""Fake Xtream Codes server for the CI Movies / TV Shows screenshots.

Serves /player_api.php (vod + series catalogs, empty live) and generated
poster PNGs at /poster/<n>.png. Everything is made up.

Movie ids are stable because the app's UITestFixture seeds watch history and
the watchlist by id: 1-3 are "watched", 13-14 are on the watchlist.
Categories hold 12 movies each: Action 1-12, Comedy 13-24, Drama 25-36,
Horror 37-48, Romance 49-60, Family 61-72, Christmas 73-84.

Usage: vod-fixture-server.py [PORT]
"""
import json
import struct
import sys
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
BASE = f"http://127.0.0.1:{PORT}"

CATS = ["Action", "Comedy", "Drama", "Horror", "Romance", "Family", "Christmas"]
TITLES = {
    "Action": ["Iron Harbor", "Last Convoy", "Red Skyline", "Falcon Run", "Night Courier", "Border Strike",
               "Steel Tide", "Ghost Protocol Zero", "Rapid Descent", "Hard Reset", "Longshot", "Overdrive"],
    "Comedy": ["Wedding Crashers Anonymous", "The Santa Switch", "Office Party Disaster", "Brunch Club", "Dad Joke Academy",
               "Moving Day", "Roommates", "Lucky Break", "Big Weekend", "The Substitute", "Holiday Mix-Up", "Backseat Drivers"],
    "Drama": ["The Quiet Year", "Salt and Iron", "Harvest Moon", "Letters Home", "A Slow River", "The Inheritance",
              "Paper Houses", "Winter Orchard", "Small Hours", "The Long Table", "Autumn Court", "Open Water"],
    "Horror": ["Haunted Hollow", "The Pumpkin Man", "Night of the Witch", "Dead Hour", "Zombie Harvest", "The Whispering",
               "Cellar Door", "Halloween Eve", "Black Manor", "Ghost Lights", "Hollow Creek", "The Visitor Below"],
    "Romance": ["Valentine's Promise", "Paris in March", "Second Spring", "Love on the Line", "Coffee and Rain", "Cupid's Detour",
                "The Letter Home", "Moonlit Pier", "A Summer to Keep", "Hearts in Order", "Dear Valentine", "Late Bloomers"],
    "Family": ["Peter and the Easter Hare", "Frosty Friends", "The Great Pie Race", "Space Pup", "Turkey Day Rescue", "Robot Neighbors",
               "Easter Egg Hunt Heroes", "Penny the Pony", "Snow Day", "The Magic Attic", "Band of Bears", "Zoo Crew"],
    "Christmas": ["Christmas at Maple Lane", "The Grinch Next Door", "Santa's Last Delivery", "Noel", "Elf Academy",
                  "A Very Merry Mix-Up", "Snowed In for Christmas", "The Nutcracker Prince", "Christmas Cookie Wars",
                  "Jingle Bell Rock Star", "The North Pole Express", "Mistletoe Mountain"],
}

movies = []
for ci, cat in enumerate(CATS):
    for i, title in enumerate(TITLES[cat]):
        n = ci * 12 + i + 1
        movies.append({
            "num": n, "name": f"{title} ({2005 + (n * 7) % 20})", "stream_type": "movie", "stream_id": n,
            "stream_icon": f"{BASE}/poster/{n}.png", "rating": f"{5.0 + ((n * 37) % 45) / 10:.1f}",
            "added": str(int(time.time()) - n * 3600), "category_id": str(ci + 1),
            "container_extension": "mp4", "plot": "A made-up film for CI screenshots.",
            "genre": cat, "releasedate": f"{2005 + (n * 7) % 20}-06-01",
        })

SERIES_NAMES = ["Harbor Lights", "Night Shift", "The Long Game", "Family Ties Redux", "Detective Marsh", "Wild Kitchen",
                "Space Colony", "Small Town Doctors", "The Heist Club", "Courtroom 9", "Island Hopping", "Rookie Year"]
series = [{
    "num": i + 1, "name": f"{n} ({2010 + i})", "series_id": i + 1, "cover": f"{BASE}/poster/{200 + i}.png",
    "plot": "A made-up series.", "category_id": str(1 + i % 3), "rating": f"{6.0 + (i * 3) % 30 / 10:.1f}",
    "genre": ["Drama", "Comedy", "Action"][i % 3], "releaseDate": f"{2010 + i}-01-01",
    "last_modified": str(int(time.time()) - i * 7200),
} for i, n in enumerate(SERIES_NAMES)]


def png(n):
    w, h = 200, 300
    r, g, b = (n * 53) % 160 + 40, (n * 97) % 160 + 40, (n * 31) % 160 + 40
    rows = b"".join(
        b"\x00" + bytes(v for x in range(w) for v in (min(255, r + y // 3), min(255, g + x // 4), b))
        for y in range(h))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


# Fake Plex and Seerr on the same port. Plex ids are 1000+, and its first movies carry the same
# names as the playlist's so linking has something to find.
def plex_movie(n, m):
    return {"type": "movie", "ratingKey": str(1000 + n), "title": m["name"].rsplit(" (", 1)[0], "year": 2005 + (n * 7) % 20,
            "thumb": f"/thumb/{n}", "summary": "A made-up film.", "duration": 7200000,
            "Guid": [{"id": f"tmdb://{500 + n}"}], "Media": [{"Part": [{"key": f"/library/parts/{n}/file.mp4"}]}],
            "addedAt": int(time.time()) - n * 86400,
            "viewOffset": 2400000 if n in (2, 4) else 0, "viewCount": 1 if n == 3 else 0,
            "lastViewedAt": int(time.time()) - n * 3600 if n <= 4 else 0}


def plex_show(n):
    return {"type": "show", "ratingKey": str(2000 + n), "title": SERIES_NAMES[n - 1], "year": 2009 + n,
            "thumb": f"/thumb/{200 + n}", "Guid": [{"id": f"tmdb://{700 + n}"}]}


def seerr_page(start, kind, count=14):
    out = []
    for i in range(start, start + count):
        item = {"id": i, "mediaType": kind, "posterPath": None, "overview": "A made-up title."}
        if kind == "movie":
            item.update(title=f"Requestable Film {i % 100}", releaseDate="2026-03-01")
        else:
            item.update(name=f"Requestable Show {i % 100}", firstAirDate="2026-03-01")
        if i % 5 == 1:
            item["mediaInfo"] = {"status": 2}
        out.append(item)
    return {"page": 1, "totalPages": 1, "results": out}


def media(path, query):
    """The fake server's answer for a Plex or Seerr address, or None."""
    films = [plex_movie(i + 1, m) for i, m in enumerate(movies[:30])]
    shows = [plex_show(i) for i in range(1, 9)]
    if path == "/":
        return {"MediaContainer": {"myPlexSubscription": True}}
    if path == "/library/sections":
        return {"MediaContainer": {"Directory": [{"key": "1", "title": "Movies", "type": "movie"},
                                                 {"key": "2", "title": "TV Shows", "type": "show"}]}}
    if path.startswith("/library/sections/"):
        if query.get("type") == "4":
            items = [{"type": "episode", "ratingKey": str(3000 + i), "title": "Pilot", "grandparentRatingKey": str(2000 + i),
                      "grandparentTitle": SERIES_NAMES[i - 1], "parentIndex": 1 + i % 2, "index": 1,
                      "addedAt": int(time.time()) - i * 86400} for i in range(1, 6)]
        else:
            items = films if path.split("/")[3] == "1" else shows
        return {"MediaContainer": {"totalSize": len(items), "Metadata": items}}
    if path == "/library/onDeck":
        return {"MediaContainer": {"Metadata": []}}
    if path == "/api/v1/status":
        return {"version": "test"}
    if path == "/api/v1/auth/me":
        return {"id": 1}
    if path == "/api/v1/request":
        return {"results": []}
    if path == "/api/v1/search/keyword":
        return {"results": [{"id": 1, "name": query.get("query", "")}]}
    if path.startswith("/api/v1/discover/") or path.endswith("/recommendations") or path == "/api/v1/search":
        kind = "tv" if "/tv" in path else "movie"
        if path.endswith("trending"):
            a, b = seerr_page(9000, "movie", 8), seerr_page(9100, "tv", 8)
            a["results"] += b["results"]
            return a
        return seerr_page(9200 + len(path) * 10, kind)
    return None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path.startswith("/poster/"):
            n = int(u.path.split("/")[-1].split(".")[0] or 0)
            return self.send(png(n), "image/png")
        if u.path.startswith("/photo/"):
            return self.send(png(int(q.get("url", "/thumb/1").rsplit("/", 1)[-1])), "image/png")
        other = media(u.path, q)
        if other is not None:
            return self.send(json.dumps(other).encode())
        a = q.get("action", "")
        cat = q.get("category_id")
        if a == "get_vod_categories":
            out = [{"category_id": str(i + 1), "category_name": c, "parent_id": 0} for i, c in enumerate(CATS)]
        elif a == "get_vod_streams":
            out = [m for m in movies if not cat or m["category_id"] == cat]
        elif a == "get_series_categories":
            out = [{"category_id": str(i + 1), "category_name": c, "parent_id": 0}
                   for i, c in enumerate(["Drama", "Comedy", "Action"])]
        elif a == "get_series":
            out = [s for s in series if not cat or s["category_id"] == cat]
        elif a in ("get_live_categories", "get_live_streams"):
            out = []
        else:
            out = {"user_info": {"auth": 1, "status": "Active", "username": "test", "password": "test",
                                 "exp_date": str(int(time.time()) + 86400 * 365), "max_connections": "1"},
                   "server_info": {"url": "127.0.0.1", "port": str(PORT), "server_protocol": "http"}}
        self.send(json.dumps(out).encode())


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
