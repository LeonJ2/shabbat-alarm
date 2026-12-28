const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const REPO = process.env.APP || '/tmp/claude-0/s/962683093703/scratchpad/v12';
const UA = v => `Mozilla/5.0 (iPhone; CPU iPhone OS ${v} like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148`;
/* the version, the stores and the sounds of the app under test, read from its own files */
const IDX = fs.readFileSync(REPO + '/index.html', 'utf8'), VER = +/name="version" content="(\d+)"/.exec(IDX)[1], BOX = /BOX = '([^']+)'/.exec(IDX)[1], FILES = `shabbat-alarm-app-${/-app-(\d+)/.exec(fs.readFileSync(REPO + '/sw.js', 'utf8'))[1]},${BOX}`, SOUNDS = fs.readdirSync(REPO + '/tones').length, NEWS = eval(/const NEWS = (\[.*?\]);/.exec(IDX)[1]);
const T = { '.html':'text/html', '.js':'text/javascript', '.mp3':'audio/mpeg', '.m4a':'audio/mp4', '.png':'image/png', '.webmanifest':'application/manifest+json' };
/* static server with a base path like GitHub Pages; `root()` may change while running (= a deploy), `down` = no network, `slow` = ms */
function serve(root) {
  const st = { root, down:false, slow:0, log:[] };
  const s = http.createServer((q, r) => { const u = new URL(q.url, 'http://x'); st.log.push(q.url);
    if (st.down) return q.socket.destroy();
    setTimeout(() => { let f = path.join(st.root, u.pathname.replace(/^\/shabbat-alarm\//, '/')); if (f.endsWith('/')) f += 'index.html';
      fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); return r.end('no'); } if (st.edit && f.endsWith('index.html')) b = Buffer.from(st.edit(b.toString())); r.writeHead(200, { 'content-type':T[path.extname(f)] || 'text/plain', 'cache-control':'max-age=600' }); r.end(b); }); }, st.slow); });
  return new Promise(ok => s.listen(0, () => { st.url = `http://localhost:${s.address().port}/shabbat-alarm/`; st.close = () => { s.closeAllConnections(); s.close(); }; ok(st); }));
}
/* in the page: shifted clock, a meter on the sound that leaves the engine, a log of everything that could show a player */
function hook({ iso, store, noResume, slowTimers }) {
  window.__si0 = window.setInterval.bind(window);
  const D = Date; let base = iso ? +new D(iso) - D.now() : 0; window.__jump = to => { base = +new D(to) - D.now(); }; { const pn = performance.now.bind(performance); let po = 0; performance.now = () => pn() + po; window.__freeze = ms => { base += ms; po += ms; }; }
  if (slowTimers) { const si = window.setInterval; window.setInterval = (f, t, ...a) => si(f, Math.max(1000, t), ...a); }
  if (iso) { const now = () => D.now() + base; window.Date = class extends D { constructor(...a) { a.length ? super(...a) : super(now()); } static now() { return now(); } }; }
  if (store && !sessionStorage.seeded) { sessionStorage.seeded = 1; localStorage.setItem('shabbat-alarm', JSON.stringify(store)); }
  const __si = window.__si0;
  const L = window.__L = []; const at = () => new Date(Date.now()).toTimeString().slice(0, 8) + '.' + String(Date.now() % 1000).padStart(3, '0'); window.__at = at;
  const S = window.__S = { on:false, runs:[], max:0, dest:0, state:() => window.__ctx && window.__ctx.state };
  const AC = window.AudioContext; window.AudioContext = class extends AC { constructor(...a) { super(...a); window.__ctx = this; if (window.__noResume) super.suspend(); (window.__all = window.__all || []).push(this); }
    resume() { if (window.__noResume) return Promise.reject(Error('blocked')); return super.resume(); } };
  window.__noResume = !!noResume;
  const con = AudioNode.prototype.connect; AudioNode.prototype.connect = function (d, ...r) {
    if (d instanceof AudioDestinationNode) S.dest++;
    if (d instanceof MediaStreamAudioDestinationNode) { let m = d.__m; if (!m) { m = d.__m = this.context.createAnalyser(); m.fftSize = 1024; const b = new Float32Array(1024), c = this.context;
      __si(() => { if (c.state === 'closed') return; m.getFloatTimeDomainData(b); let p = 0; if (c.state === 'running') for (const x of b) p = Math.max(p, Math.abs(x)); S.peak = p; S.max = Math.max(S.max, p);
        const now = Date.now(); if (p > .0004) { S.quiet = 0; if (!S.on) { S.on = true; S.runs.push([now, 0]); L.push('SOUND ' + at()); } }
        else if (S.on) { S.quiet = S.quiet || now; if (now - S.quiet > 700 || c.state !== 'running') { S.on = false; S.runs[S.runs.length - 1][1] = S.quiet; L.push('SILENT ' + at()); } } }, 10); }
      con.call(this, m); }
    return con.call(this, d, ...r); };
  let type = 'auto'; const sess = { get type() { return type; }, set type(v) { if (v !== type) { L.push('TYPE ' + v + ' ' + at()); type = v; } }, state:'inactive', addEventListener() {} };
  Object.defineProperty(navigator, 'audioSession', { configurable:true, get:() => sess });
  window.__music = false; window.__stole = []; window.__takes = 0;
  window.__other = on => { window.__music = on; if (on && (type === 'playback' || type === 'auto')) { for (const e of window.__els) if (!e.paused) e.pause(); if (window.__ctx && window.__ctx.state === 'running') AudioContext.prototype.suspend.call(window.__ctx); } };
  const pl = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { if (type === 'playback' || type === 'auto') { window.__takes++; if (window.__music) { window.__stole.push(Date.now()); L.push('STOLE ' + at()); window.__music = false; } } return pl.call(this); };
  const AU = window.Audio; window.__els = []; window.Audio = function (...a) { const e = new AU(...a); window.__els.push(e); return e; }; window.Audio.prototype = AU.prototype;
  const ms = navigator.mediaSession, trap = k => { L.push('MEDIASESSION ' + k); }; const pr = Object.getPrototypeOf(ms), md = Object.getOwnPropertyDescriptor(pr, 'metadata'), ps = Object.getOwnPropertyDescriptor(pr, 'playbackState');
  Object.defineProperty(pr, 'metadata', { get() { return md.get.call(this); }, set(v) { trap('metadata'); md.set.call(this, v); } }); Object.defineProperty(pr, 'playbackState', { get() { return ps.get.call(this); }, set(v) { trap('state'); ps.set.call(this, v); } });
  const sa = pr.setActionHandler; pr.setActionHandler = function (...a) { trap('handler ' + a[0]); return sa.apply(this, a); };
  window.__errs = []; addEventListener('error', e => __errs.push(e.message)); addEventListener('unhandledrejection', e => __errs.push('promise ' + (e.reason && e.reason.message || e.reason)));
  window.__hide = h => { Object.defineProperty(document, 'hidden', { configurable:true, get:() => h }); Object.defineProperty(document, 'visibilityState', { configurable:true, get:() => h ? 'hidden' : 'visible' }); document.dispatchEvent(new Event('visibilitychange')); };
}
async function launch() { return chromium.launch({ args:['--autoplay-policy=user-gesture-required'] }); }
async function page(b, st, o = {}) {
  const c = await b.newContext(Object.assign({ viewport:{ width:390, height:844 }, userAgent:UA(o.os || '18_6'), hasTouch:true, isMobile:true, locale:'en-US', timezoneId:o.tz || 'America/New_York', serviceWorkers:o.sw ? 'allow' : 'block' }, o.ctx || {}));
  await c.addInitScript(v => { window.__VER = v; }, VER); await c.addInitScript(hook, o); await c.addInitScript(() => { try { Object.defineProperty(navigator, 'standalone', { get:() => true }); } catch {} });
  const p = await c.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/ERR_|404/.test(m.text())) p.errs.push(m.text()); });
  if (!o.noGoto) { await p.goto(st.url); await p.waitForSelector('#alarms li, #empty:not([hidden])'); } p.ctx = c; return p;
}
const txt = (p, s) => p.$eval(s, e => e.textContent); const vis = (p, s) => p.$eval(s, e => !e.hidden && e.getClientRects().length > 0);
let bad = 0; const check = (name, ok, extra) => { if (!ok) bad++; console.log((ok ? '  ok   ' : '  FAIL ') + name + (extra !== undefined ? '   [' + extra + ']' : '')); return ok; };
const end = async (b, st) => { await b.close(); st && st.close(); console.log(bad ? `${bad} FAILED` : 'all ok'); process.exit(bad ? 1 : 0); };
const nap = ms => new Promise(r => setTimeout(r, ms));
module.exports = { VER, BOX, FILES, SOUNDS, NEWS, REPO, UA, serve, hook, launch, page, txt, vis, check, end, nap };
