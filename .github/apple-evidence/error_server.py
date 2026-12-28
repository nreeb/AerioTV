"""FORK-ONLY. Loopback only: error_server.py <port>. /<number>.m3u answers with that HTTP error, /late.m3u takes 40 s, everything else is fine."""
import re, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        m = re.match(r'/(\d{3})\.m3u', self.path); code = int(m[1]) if m else 200
        if self.path.startswith('/late'): time.sleep(40)
        try: self.send_response(code); self.send_header('Content-Length', '0'); self.end_headers()
        except OSError: pass
    do_HEAD = do_GET
ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
