"""FORK-ONLY. A made-up M3U playlist of 12 channels with a guide, loopback only: moved_server.py <port>. Channels 1 to 4 have a program "Match", at the time
/ctl/start picks (the next half hour and one hour more). After /ctl/move: 1 is 30 minutes later, 2 is 30 minutes earlier, 3 is two hours later, 4 is where it was."""
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT = int(sys.argv[1]); N = 12; MOVE = {1: 1, 2: -1, 3: 4, 4: 0}; state = {'base': 0, 'moved': False}; log = []
def start(): state.update(base=int(time.time() // 1800 * 1800) + 5400, moved=False); log.clear()
start()
LIST = ('#EXTM3U\n' + ''.join(f'#EXTINF:-1 tvg-id="chan{n}.test" tvg-chno="{n}" group-title="Test",Channel {n}\nhttp://127.0.0.1:{PORT}/live/{n}.ts\n' for n in range(1, N + 1))).encode()
def guide():
    s = lambda t: time.strftime('%Y%m%d%H%M%S +0000', time.gmtime(t)); b = state['base']; x = '<?xml version="1.0" encoding="UTF-8"?>\n<tv>\n'
    x += ''.join(f'<channel id="chan{n}.test"><display-name>Channel {n}</display-name></channel>\n' for n in range(1, N + 1))
    for n in range(1, N + 1):
        at = MOVE.get(n, 99) if state['moved'] else (0 if n in MOVE else 99)
        x += ''.join(f'<programme start="{s(b + k * 1800)}" stop="{s(b + k * 1800 + 1800)}" channel="chan{n}.test"><title>{"Match" if k == at else f"News {k + 10}"}</title></programme>\n' for k in range(-8, 48))
    return (x + '</tv>\n').encode()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/ctl/start': start(); b = json.dumps(state).encode()
        elif p == '/ctl/move': state['moved'] = True; log.clear(); b = json.dumps(state).encode()
        elif p == '/ctl/log': b = json.dumps(log).encode()
        elif p == '/list.m3u': b = LIST
        elif p == '/guide.xml': b = guide()
        else: b = b'ok'
        if p == '/guide.xml' and self.command == 'GET': log.append([time.time(), 'guide', state['moved']])
        try: self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.command == 'GET' and self.wfile.write(b)
        except OSError: pass
    do_HEAD = do_GET
ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
