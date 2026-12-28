import http.server, os, re, sys, threading, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); cfg = {'mode': 'none', 'ring': '70'}; T0 = time.time(); out = open(sys.argv[1], 'a', buffering=1); lock = threading.Lock(); mark = [0]
def folder(mode): return 'app14' if 'v14' in mode else 'app12' if 'v12' in mode else 'app'
def real(mode, ring):          # the real page, with one test alarm `ring` seconds after the first tap, and with a diary
    s = open(HERE + '/site/' + folder(mode) + '/index.html').read(); ver = re.search(r'name="version" content="(\d+)"', s)[1]
    def rep(a, b):
        nonlocal s
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    rep("let trial = null; ", "let trial = null; document.addEventListener('click', () => { if (!window.__t) { window.__t = 1; trial = { id:'test', due:Date.now() + " + ring + "000, sound:'sunrise', len:30, trial:true }; } }, true); ")
    if 'soft' in mode or 'far' in mode: rep('TIGHT = 20 * MIN', 'TIGHT = 0')          # wait like in a real night
    if 'soft' in mode: rep('HOLD = 4 * HOUR, REACH = 26 * HOUR', 'HOLD = 0, REACH = 0')   # share the sound until 30 s before
    if 'shabbat' in mode: rep('const shabbat = t => {', 'const shabbat = t => { return true;')      # as if it were Shabbat now
    rep("setTimeout(check, 4e3);\n", "setTimeout(check, 4e3);\n" + DIARY.replace('%MODE%', mode).replace('%EVERY%', '120' if int(ring) > 900 else '10'))
    return s.replace('<script>', "<script>localStorage.setItem('shabbat-alarm-version', JSON.stringify({ v:%V, at:Date.now() })); localStorage.setItem('shabbat-alarm', JSON.stringify({ %OWN% way:0, sure:%s, alarms:[{ id:1, time:'08:00', days:[6], on:true, sound:'sunrise', len:30 }] }));</script>\n<script>".replace('sure:%s', 'sure:false' if 'far' in mode else 'sure:true').replace('%V', ver), 1).replace('%OWN%', 'call:true,' if 'own' in mode else '')
DIARY = """
{ const t0 = Date.now(), log = x => { fetch('/log?m=%MODE%&e=' + encodeURIComponent(((Date.now() - t0) / 1000).toFixed(1) + ' ' + x)).catch(() => {}); };
  let key = '', n = 0, said = false, heard = null; const S = navigator.audioSession;
  log('page opened standalone=' + navigator.standalone + ' ' + navigator.userAgent.replace(/.*OS (\\d+_\\d+).*/, 'iOS $1'));
  for (const e of ['pause', 'playing', 'ended', 'error']) { live.addEventListener(e, () => log('live ' + e)); bell.addEventListener(e, () => log('spare ' + e)); }
  setInterval(() => {
    if (armed && !said) { said = true; log('ARM'); }
    const k = [document.visibilityState, S ? S.type + '/' + S.state : 'no session', mode + (steady ? '' : ' starting'), taken ? 'TAKEN' : '', ring ? 'RINGING by ' + ring.plan.kind : '', live.paused ? 'live PAUSED' : 'live on', ctx ? ctx.state : '-', trouble].filter(Boolean).join(', ');
    if (k !== key || ++n % (location.search ? 10 : %EVERY%) === 0) { key = k; n = 0; log('. ' + k + ' | ' + (ctx ? ctx.currentTime.toFixed(1) : '') + (ring ? ' rang for ' + sounded(ring).toFixed(1) : trial ? ' left ' + ((trial.due - Date.now()) / 1000).toFixed(1) : '')); }
    if (store.result && heard !== store.result) { heard = store.result; log('RESULT ' + JSON.stringify(store.result)); if ('%MODE%'.includes('twice') && !window.__two) { window.__two = 1; trial = { id:'test', due:Date.now() + 7e4, sound:'sunrise', len:30, trial:true }; } }
  }, 500); }
"""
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
        if cfg['mode'].startswith('app'):
            if u.path == '/': return self.send(real(cfg['mode'], cfg['ring']), 'text/html; charset=utf-8')
            self.directory = HERE + '/site/' + folder(cfg['mode']); return super().do_GET()
        if u.path in ('/', '/lab.html'): return self.send(open(HERE + '/site/lab.html').read().replace('%MODE%', cfg['mode']).replace('%RING%', cfg['ring']), 'text/html; charset=utf-8')
        self.directory = HERE + '/site'; return super().do_GET()
http.server.ThreadingHTTPServer(('', 8080), H).serve_forever()
