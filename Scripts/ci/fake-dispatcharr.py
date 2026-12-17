#!/usr/bin/env python3
"""A tiny Dispatcharr stand-in for the blackout probe (fork only).

Usage: fake-dispatcharr.py SCENARIO [PORT]

Lists a channel's streams and serves each stream_hash as a real-time MPEG-TS
feed made from one of slate-a.ts, slate-b.ts or moving.ts.
"""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RATE = 325000
PREFILL = 6.0
SCENARIOS = {
    # hash -> file. "chan" is the channel's own URL (the server's first feed).
    "found": {"chan": "slate-a", "h1": "slate-a", "h2": "slate-b", "h3": "moving"},
    "allout": {"chan": "slate-a", "h1": "slate-a", "h2": "slate-b"},
    "moving": {"chan": "moving", "h1": "moving", "h2": "slate-a"},
}
FEEDS = SCENARIOS[sys.argv[1]]
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8080


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def say(self, text):
        print(f"[FAKE] {time.strftime('%H:%M:%S', time.gmtime())} {text}", flush=True)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/proxy/ts/stream/"):
            return self.stream(path.rsplit("/", 1)[1])
        if path == "/api/channels/channels/1/streams/":
            body = [{"id": int(h[1:]), "name": f"Feed {h[1:]}", "m3u_account": None,
                     "stream_stats": None, "stream_hash": h}
                    for h in FEEDS if h != "chan"]
            self.say("streams listed")
        else:
            self.say(f"other request {path}")
            body = []
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def stream(self, name):
        if name not in FEEDS:
            self.send_error(404)
            return
        data = open(FEEDS[name] + ".ts", "rb").read()
        self.say(f"stream {name} ({FEEDS[name]}) connected")
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.end_headers()
        start, sent = time.time(), 0
        try:
            while sent < len(data):
                end = int((PREFILL + time.time() - start) * RATE)
                end = min(len(data), end - end % 188)
                self.wfile.write(data[sent:end])
                sent = end
                time.sleep(0.25)
        except (BrokenPipeError, ConnectionResetError):
            self.say(f"stream {name} disconnected")


ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
