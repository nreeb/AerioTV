"""FORK-ONLY. A made-up playlist of 5,000 channels with an ETag, as an ordinary web server sends it. "Not changed" (304) when the app
asks with the ETag it has. The list changes once the file <out>/changed is there. m3u_server.py <port> <out dir>"""
import hashlib, http.server, json, os, sys, time
port, out = int(sys.argv[1]), sys.argv[2]; log = []
def playlist():
    first = 'New Channel 1' if os.path.exists(f'{out}/changed') else 'Channel 1'
    return ('#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-id="c{n}" tvg-chno="{n}" tvg-logo="http://127.0.0.1:{port}/logo/{n}.png" group-title="Group {n // 250 + 1}",{first if n == 1 else f"Channel {n}"}\nhttp://127.0.0.1:{port}/s/{n}.m3u8\n' for n in range(1, 5001))).encode()
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split('?')[0]; b = b'ok'; code = 200; tag = None
        if p == '/list.m3u':
            b = playlist(); tag = f'"{hashlib.md5(b).hexdigest()}"'
            if self.headers.get('If-None-Match') == tag: code, b = 304, b''
            log.append([time.time(), code, len(b)])
        elif p == '/ctl/log': b = json.dumps(log).encode()
        elif p != '/': code, b = 404, b''
        self.send_response(code)
        if tag: self.send_header('ETag', tag)
        if code != 304: self.send_header('Content-Length', str(len(b)))
        self.end_headers(); self.wfile.write(b)
http.server.ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
