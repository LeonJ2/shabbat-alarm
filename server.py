import http.server, os, sys, threading, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); cfg = {'mode': 'none', 'ring': '70'}; T0 = time.time(); out = open(sys.argv[1], 'a', buffering=1); lock = threading.Lock(); mark = [0]
class H(http.server.SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, body, kind='text/plain'):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(200); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(b))); self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/set': cfg.update(q); mark[0] = os.path.getsize(sys.argv[1]); return self.send('ok')
        if u.path == '/log':
            with lock: out.write(f"{time.time() - T0:7.2f} {q.get('m', ''):>12} {q.get('e', '')}\n")
            return self.send('ok')
        if u.path == '/seen':
            with lock: hit = any(q.get('e', '') in l and l.split()[1] == q.get('m', '') for l in open(sys.argv[1]).read()[mark[0]:].splitlines() if len(l.split()) > 1)
            return self.send('yes' if hit else 'no')
        if u.path in ('/', '/lab.html'): return self.send(open(HERE + '/site/lab.html').read().replace('%MODE%', cfg['mode']).replace('%RING%', cfg['ring']), 'text/html; charset=utf-8')
        self.directory = HERE + '/site'; return super().do_GET()
http.server.ThreadingHTTPServer(('', 8080), H).serve_forever()
