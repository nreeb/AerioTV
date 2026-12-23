"""A playlist server: /put/<v> publishes version v, /tags/off stops naming versions, /sent counts full answers."""
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

state = {"v": "1", "tags": True, "sent": 0}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parts = self.path.strip("/").split("/")
        body = b"ok"
        tag = None
        if parts[0] == "put":
            state["v"] = parts[1]
        elif parts[0] == "tags":
            state["tags"] = parts[1] == "on"
        elif parts[0] == "sent":
            body = str(state["sent"]).encode()
        else:
            tag = '"v%s"' % state["v"] if state["tags"] else None
            if tag and self.headers.get("If-None-Match") == tag:
                self.send_response(304)
                self.end_headers()
                return
            state["sent"] += 1
            body = ("#EXTM3U\n#EXTINF:-1,Channel %s\nhttp://example.com/1.ts\n" % state["v"]).encode()
        self.send_response(200)
        if tag:
            self.send_header("ETag", tag)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Handler)
with open(sys.argv[1], "w") as f:
    f.write(str(server.server_port))
server.serve_forever()
