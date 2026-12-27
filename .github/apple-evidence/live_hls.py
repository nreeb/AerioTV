"""FORK-ONLY. The made-up playlist and guide of fake_tv.py, and live HLS channels that repeat 40 s of a test picture for ever."""
import json, os, re, subprocess, sys, tempfile, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
here = os.path.dirname(os.path.abspath(__file__)); port = int(sys.argv[1]); t0 = time.time() - 40; N = 10; log = []
out = tempfile.mkdtemp(); subprocess.run([sys.executable, f'{here}/../apple-sim/fake_tv.py', out, f'http://127.0.0.1:{port}'], check=True)
class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def do_HEAD(self): self.do_GET()
    def do_GET(self):
        p = self.path.split('?')[0]; code = 200; kind = 'text/plain'
        if p in ('/test.m3u', '/test.xml'): b = open(out + p, 'rb').read(); log.append(p)
        elif re.fullmatch(r'/stream/\d+\.m3u8', p):
            now = int((time.time() - t0) / 4); first = now - 4; kind = 'application/vnd.apple.mpegurl'; log.append(p)
            lines = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:4', f'#EXT-X-MEDIA-SEQUENCE:{first}', f'#EXT-X-DISCONTINUITY-SEQUENCE:{(first - 1) // N}']
            for k in range(first, now): lines += (['#EXT-X-DISCONTINUITY'] if k % N == 0 else []) + ['#EXTINF:4.0,', f'/seg/{k}.ts']
            b = ('\n'.join(lines) + '\n').encode()
        elif re.fullmatch(r'/seg/\d+\.ts', p): b = open(f'{here}/hls/s{int(p[5:-3]) % N}.ts', 'rb').read(); kind = 'video/mp2t'; log.append('segment')
        elif p == '/ctl/log': b = json.dumps({x: log.count(x) for x in dict.fromkeys(log)}).encode()
        else: b = b'ok'; code = 200 if p == '/' else 404
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(b))); self.end_headers()
        if self.command != 'HEAD': self.wfile.write(b)
ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
