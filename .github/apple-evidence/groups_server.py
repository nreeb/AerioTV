"""FORK-ONLY. A made-up playlist of 24 groups with one channel in each, numbered 1 to 24."""
import http.server, sys
M = '#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-id="c{n}" tvg-chno="{n}" group-title="Group {n:02d}",Channel {n:02d}\nhttp://127.0.0.1:{sys.argv[1]}/s/{n}.m3u8\n' for n in range(1, 25))
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = {'/test.m3u': M.encode(), '/': b'ok'}.get(self.path.split('?')[0]); self.send_response(200 if b else 404)
        self.send_header('Content-Length', str(len(b or b''))); self.end_headers(); self.wfile.write(b or b'')
http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
