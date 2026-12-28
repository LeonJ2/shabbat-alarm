"""The app in WebKitGTK (Safari's engine). args: port, part (screens|sounds|ring|update), old version"""
import re, json, sys, time, subprocess, urllib.request, os, base64, glob, signal
D = os.path.dirname(os.path.abspath(__file__)); APP = os.environ.get('APP', '/tmp/claude-0/s/962683093703/scratchpad/v12'); IDX = open(APP + '/index.html').read(); VER = re.search(r'name="version" content="(\d+)"', IDX)[1]; FILES = 'shabbat-alarm-app-' + re.search(r'-app-(\d+)', open(APP + '/sw.js').read())[1] + ',' + re.search(r"BOX = '([^']+)'", IDX)[1]; COUNT = len(os.listdir(APP + '/tones')); port, part = sys.argv[1:3]; upd = part == 'update'; N = 3 if upd else 1; bad = 0; OLD = sys.argv[3] if len(sys.argv) > 3 else 'v9'
env = dict(os.environ, NO_PROXY='*', no_proxy='*', GST_DEBUG='0', HOME=f'{D}/home-{port}'); env.pop('HTTPS_PROXY', None); os.makedirs(env['HOME'], exist_ok=True)
srv = subprocess.Popen(['node', D + '/srv.js', str(N), OLD if upd else 'new'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); urls = json.loads(srv.stdout.readline())
def cmd(c): srv.stdin.write(c + '\n'); srv.stdin.flush(); srv.stdout.readline()
drv = subprocess.Popen(['xvfb-run', '-a', 'WebKitWebDriver', '--port=' + port, '--host=127.0.0.1'], env=env, stdout=open(f'{D}/drv-{port}.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True)
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(m, p, b=None):
    r = urllib.request.Request(f'http://127.0.0.1:{port}{p}', method=m, data=json.dumps(b).encode() if b is not None else None, headers={'content-type': 'application/json'})
    try: return json.loads(op.open(r, timeout=20).read())['value']
    except urllib.error.HTTPError as e: return {'error': e.read().decode()[:300]}
def check(n, ok, x=''):
    global bad; bad += not ok; print(('  ok   ' if ok else '  FAIL ') + n + (f'   [{x}]' if x != '' else ''), flush=True)
try:
    for _ in range(60):
        try: call('GET', '/status'); break
        except Exception: time.sleep(.1)
    c = glob.glob('/usr/lib/x86_64-linux-gnu/webkit*gtk-*/MiniBrowser'); s = call('POST', '/session', {'capabilities': {'alwaysMatch': {'webkitgtk:browserOptions': {'binary': c[0], 'args': ['--automation']}}}}); sid = '/session/' + s['sessionId']; print('browser', s['capabilities'].get('browserVersion'))
    js = lambda code, *a: call('POST', sid + '/execute/sync', {'script': code, 'args': list(a)})
    def click(css):
        e = call('POST', sid + '/element', {'using': 'css selector', 'value': css}); r = e if 'error' in e else call('POST', sid + '/element/' + list(e.values())[0] + '/click', {})
        if r: check('click ' + css, False, json.dumps(r)[:200])
    def until(code, sec=9):
        t = time.time()
        while time.time() - t < sec:
            if js('return !!(' + code + ')') is True: return True
            time.sleep(.05)
        return False
    def shot(n): open(f'{D}/{n}.png', 'wb').write(base64.b64decode(call('GET', sid + '/screenshot')))
    go = lambda u: call('POST', sid + '/url', {'url': u}); again = lambda: (call('POST', sid + '/refresh', {}), until("document.getElementById('version')")); call('POST', sid + '/window/rect', {'width': 430, 'height': 900})
    V = "document.querySelector('meta[name=version]').content"; T = lambda i: js(f"return document.getElementById('{i}').textContent"); READY = "document.getElementById('status').textContent === 'Ready ✓'"
    HOOK = "window.__e = []; addEventListener('error', e => __e.push(e.message)); addEventListener('unhandledrejection', e => __e.push('p ' + e.reason)); window.__m = window.__m || []; const pl = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { if (!__m.includes(this)) __m.push(this); return pl.call(this); }; const md = AudioContext.prototype.createMediaStreamDestination; AudioContext.prototype.createMediaStreamDestination = function () { window.__ctx = this; return md.call(this); };"
    def seed(st, v=9): js("localStorage.setItem('shabbat-alarm', arguments[0]); localStorage.setItem('shabbat-alarm-version', JSON.stringify({ v:arguments[1], at:Date.now() - 864e5 }))", json.dumps(st), v); again()
    if not upd:
        go(urls[0]); until("document.getElementById('version')"); print('sound session in this engine:', js('return typeof navigator.audioSession'))
        seed({'alarms': [{'id': 1, 'time': '08:15', 'days': [6], 'on': True, 'sound': 'oud', 'len': 30}], 'mine': []}, int(VER) if part != 'screens' else 9); js(HOOK)
    if part == 'screens':
        check('update pop-up', until("!document.getElementById('pop').hidden") and T('popTitle') == 'App updated ✓'); time.sleep(.4); shot('g1'); click('#popYes'); check('one tap: ready', until(READY, 6), T('status')); check('says when', T('note').startswith('Rings Saturday 8:15'), T('note')); time.sleep(.2); shot('g2'); check('engine is off while waiting, page stays awake', until("__ctx.state === 'suspended' && __m.some(m => !m.paused)", 4), js("return __ctx.state + ' ' + __m.map(m => m.paused)"))
        click('.open'); time.sleep(.4); shot('g3'); js("const p = document.getElementById('pick'); p.value = '09:40'; p.dispatchEvent(new Event('input', { bubbles:true }))"); click('#days [data-d="5"]'); check('edit', T('time').startswith('9:40') and T('daysText') == 'Fri, Sat', T('time') + ' ' + T('daysText')); click('#saveAlarm'); time.sleep(.3); check('saved', '9:40' in T('alarms') and 'Friday' in T('note') or '9:40' in T('note'), T('note')); click('.switch'); time.sleep(.4); check('off', T('note') == 'All alarms are off.' and js("return __m.every(m => m.paused)") is True); click('.switch'); check('on again', until(READY, 6)); click('#openTest'); time.sleep(.4); shot('g4'); check('no errors', js('return __e.length') == 0, js('return __e.join()'))
    if part == 'sounds':
        click('#start'); until(READY, 6); click('.open'); time.sleep(.5); click('#openSounds'); time.sleep(.5); shot('g5'); heard = 0; js("window.__an = 0; const f = AudioNode.prototype.connect; AudioNode.prototype.connect = function (d, ...a) { if (d instanceof MediaStreamAudioDestinationNode) { if (!d.__a) { d.__a = this.context.createAnalyser(); const b = new Float32Array(2048); setInterval(() => { d.__a.getFloatTimeDomainData(b); window.__lv = Math.max(...b.map(Math.abs)); }, 50); } f.call(this, d.__a); } return f.call(this, d, ...a); }")
        for i in js("return [...document.querySelectorAll('#list [data-s]')].map(b => b.dataset.s)"):
            js("document.querySelector('[data-s=' + arguments[0] + ']').scrollIntoView({ block:'center' }); window.__lv = 0", i); click(f'#list [data-s={i}]'); ok = until("__lv > .02 && __ctx.state === 'running'", 6); heard += ok
            if not ok: print('   not heard', i, js("return [__lv, __ctx.state, document.getElementById('soundName').textContent].join()"))
        check(f'all {COUNT} sounds play in this engine', heard == COUNT, heard); click('#sounds .done'); check('stops with Done', until("__ctx.state === 'suspended'", 4), js('return __ctx.state')); check('no errors', js('return __e.length') == 0, js('return __e.join()'))
    if part == 'ring':
        click('#openTest'); print('sheet open:', until("!document.getElementById('tests').hidden", 3), js("return [__e.join(), document.getElementById('status').textContent].join('|')")); time.sleep(.7); click('[data-w="0"]'); check('test rings', until("!document.getElementById('ring').hidden", 5)); t = time.time(); time.sleep(1); shot('g6'); check('engine runs', js("return __ctx.state") == 'running'); check('stops by itself after 30 s', until("document.getElementById('ring').hidden", 40) and 28.5 < time.time() - t < 31.5, f'{time.time() - t:.1f} s'); check('asks', until("/Did you hear it/.test(document.getElementById('testBig').textContent)", 3), T('testBig')); time.sleep(.3); shot('g7'); click('#yes'); check('it works', T('testBig') == 'It works ✓'); check('ready again', until(READY, 4) and until("__ctx.state === 'suspended'", 6), js("return __ctx.state")); check('no errors', js('return __e.length') == 0, js('return __e.join()'))
    if upd:
        for i, u in enumerate(urls):
            go(u); a = until("document.readyState === 'complete' && navigator.serviceWorker.controller", 12); time.sleep(.3)
            js("localStorage.setItem('shabbat-alarm', JSON.stringify({ alarms:[{ id:1, time:'08:15', days:[6], on:true, sound:'oud', len:30 }], plan:{ time:'08:15', days:[6], min:5 }, mine:[], step:0, test:{ sound:'oud', len:30 } })); localStorage.setItem('shabbat-alarm-version', JSON.stringify({ v:+arguments[0], at:Date.now() }))", OLD[1:]); again(); until("navigator.serviceWorker.controller", 12); old = js('return ' + V)
            cmd(f'deploy {i}')
            js("const n = Date.now; Date.now = () => n() + 7e4; const h = x => { Object.defineProperty(document, 'hidden', { configurable:true, get:() => x }); document.dispatchEvent(new Event('visibilitychange')); }; h(true); h(false)"); p = until("!document.getElementById('pop').hidden"); time.sleep([0, .2, .5][i]); t = time.time()
            js("setTimeout(() => document.getElementById('popYes').click(), 0)"); time.sleep(.1); ok = until(V + f" === '{VER}'", 12); check(f'round {i + 1}: version {old} open, Update now, version {VER} opens', a and p and ok, f'{time.time() - t:.1f} s'); check('   and says so', until("document.getElementById('popTitle').textContent === 'App updated ✓' && !document.getElementById('pop').hidden")); click('#popYes'); check('   OK turns the alarm on', until(READY, 6), T('status') + T('note'))
            k = lambda: (js("window.__k = 0; caches.keys().then(k => { window.__k = k.sort().join(); })"), until('window.__k', 3), js('return window.__k'))[-1]; t = time.time(); x = ''
            while time.time() - t < 8 and x != FILES: x = k(); time.sleep(.1)
            check('   old files are gone', x == FILES, x); cmd(f'down {i}'); go(u); check('   opens without internet', until("document.getElementById('version') && " + V + f" === '{VER}'"))
finally:
    os.killpg(drv.pid, signal.SIGTERM); srv.kill()
print('all ok' if not bad else f'{bad} FAILED')
