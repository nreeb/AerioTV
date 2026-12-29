"""FORK-ONLY. A made-up playlist of 12 channels with a pink logo each. Refuses the logos (503) until /ctl/good; /ctl/bad starts over. /ctl/log lists the logo requests."""
import http.server, json, struct, sys, time, zlib
P = f'http://127.0.0.1:{sys.argv[1]}'; good = [False]; log = []
M = ('#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-id="c{n}" tvg-chno="{n}" tvg-logo="{P}/logo/{n}.png" group-title="Test",Channel {n:02d}\n{P}/s/{n}.m3u8\n' for n in range(1, 13))).encode()
chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
PNG = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 320, 180, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress((b'\0' + b'\xff\0\xff' * 320) * 180)) + chunk(b'IEND', b'')
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        p = self.path.split('?')[0]; code = 200; b = {'/': b'ok', '/test.m3u': M}.get(p)
        if p in ('/ctl/bad', '/ctl/good'): good[0] = p == '/ctl/good'; b = b'ok'; (log.clear() if not good[0] else None)
        elif p == '/ctl/log': b = json.dumps(log).encode()
        elif p.startswith('/logo/'): log.append([round(time.time(), 1), p[6:-4], good[0]]); code, b = (200, PNG) if good[0] else (503, b'not now')
        if b is None: code, b = 404, b''
        self.send_response(code); self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
