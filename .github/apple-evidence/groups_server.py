"""FORK-ONLY. A made-up playlist of six groups with two channels in each. /ctl/away?g=<group> leaves that group out, /ctl/away without a name brings all back."""
import http.server, json, sys, urllib.parse
GROUPS = ['Hockey | NHL', 'Hockey | AHL', 'News', 'Films', 'Kids', 'Music']; away = ['']; log = []
def playlist():
    n = 0; s = '#EXTM3U\n'
    for g in GROUPS:
        for i in (1, 2):
            n += 1
            if g != away[0]: s += f'#EXTINF:-1 tvg-id="c{n}" tvg-chno="{n}" group-title="{g}",{g.replace(" | ", " ")} {i}\nhttp://127.0.0.1:{sys.argv[1]}/s/{n}.m3u8\n'
    return s.encode()
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); b = None
        if u.path == '/ctl/away': away[0] = urllib.parse.parse_qs(u.query).get('g', [''])[0]; log.clear(); b = b'ok'
        elif u.path == '/ctl/log': b = json.dumps(log).encode()
        elif u.path == '/test.m3u': log.append(away[0] or 'all there'); b = playlist()
        elif u.path == '/': b = b'ok'
        self.send_response(200 if b else 404); self.send_header('Content-Length', str(len(b or b''))); self.end_headers(); self.wfile.write(b or b'')
http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
