#!/usr/bin/env python3
"""Serves a constant-bitrate MPEG-TS file as a bursty live feed that then dies.

Usage: fake-live-feed.py FEED.ts BYTES_PER_SECOND [PORT]

The clock starts at the first connection. A short prefill goes out at once,
then the server stays silent for 3 to 10 s and sends everything that "aired"
in that time in one burst, so the average rate is real time. After DEAD_AT
seconds it sends nothing more and keeps the connection open.
"""
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = open(sys.argv[1], "rb").read()
RATE = int(sys.argv[2])
PORT = int(sys.argv[3]) if len(sys.argv) > 3 else 8080

PREFILL = 6.0
SMOOTH_FOR = 30.0  # real-time delivery first, so the player is up and playing
DEAD_AT = 100.0
GAPS = [9, 4, 10, 6, 8, 3, 10, 7, 5, 9]
started = None


def bursts():
    """Seconds after start at which data is released."""
    t, i = 0.0, 0
    while t < SMOOTH_FOR:
        t += 0.5
        yield t
    while True:
        t += GAPS[i % len(GAPS)]
        i += 1
        if t >= DEAD_AT:
            return
        yield t


def offset(seconds):
    n = int((PREFILL + seconds) * RATE)
    return min(len(DATA), n - n % 188)


class Feed(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def say(self, text):
        print(f"[FEED] t={time.time() - started:6.1f}s {text}", flush=True)

    def do_GET(self):
        global started
        if self.path == "/health":  # does not start the clock
            self.send_response(200)
            self.end_headers()
            return
        if "/proxy/ts/stream/" not in self.path:  # API calls: not the feed
            self.send_response(404)
            self.end_headers()
            return
        if started is None:
            started = time.time()
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.end_headers()
        now = time.time() - started
        self.say("client connected")
        try:
            sent = 0
            if now < DEAD_AT:
                # A late joiner starts at the live point, with its own prefill.
                sent = max(0, offset(now) - int(PREFILL * RATE) // 188 * 188)
                self.wfile.write(DATA[sent:offset(now)])
                sent = offset(now)
            for at in bursts():
                if at <= now:
                    continue
                time.sleep(max(0, started + at - time.time()))
                end = offset(at)
                self.wfile.write(DATA[sent:end])
                if at > SMOOTH_FOR:
                    self.say(f"burst {(end - sent) / RATE:.1f}s of media")
                sent = end
            time.sleep(max(0, started + DEAD_AT - time.time()))
            self.say("feed is now dead")
            time.sleep(600)
        except (BrokenPipeError, ConnectionResetError):
            self.say("client disconnected")


ThreadingHTTPServer(("127.0.0.1", PORT), Feed).serve_forever()
