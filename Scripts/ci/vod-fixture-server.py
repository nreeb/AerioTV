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
