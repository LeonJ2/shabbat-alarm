/* A model of the iPhone inside the page: its own clock, sleep, locked screen, other apps' music, calls, and the rules of WebKit
   for sound. Lets the real app run through weeks in seconds. `rules` picks how strict the iPhone is. */
function phone({ start, rules, store, seed }) {
  const D = window.Date; let mono = 0, off = +new D(start); const wall = () => Math.round(mono + off);
  let rnd = seed || 1; const rand = () => (rnd = (rnd * 16807) % 2147483647) / 2147483647, between = (a, b) => a + rand() * (b - a);
  const q = []; let seq = 0, hidden = false; const P = window.P = { errs:[], log:[], heard:[], stole:[], buzz:[], cuts:[], held:0, slept:0, ticks:0, rand, between };
  const note = (...a) => { if (P.log.length < 4000) P.log.push(new D(wall()).toLocaleString('en-US', { weekday:'short', hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23' }) + ' ' + a.join(' ')); }; P.note = note;
  window.setTimeout = (f, t = 0, ...a) => { q.push({ id:++seq, at:mono + Math.max(0, +t || 0), f:() => f(...a) }); return seq; };
  window.setInterval = (f, t, ...a) => { q.push({ id:++seq, at:mono + t, every:t, f:() => f(...a) }); return seq; };
  window.clearTimeout = window.clearInterval = id => { const i = q.findIndex(e => e.id === id); if (i >= 0) q.splice(i, 1); };
  performance.now = () => mono;
  window.Date = class extends D { constructor(...a) { a.length ? super(...a) : super(wall()); } static now() { return wall(); } };
  const still = async () => { for (let i = 0; i < 12; i++) await null; };
  window.onerror = m => { P.errs.push(m); };
  if (store) localStorage.setItem('shabbat-alarm', JSON.stringify(store));
  Object.defineProperty(document, 'hidden', { configurable:true, get:() => hidden }); Object.defineProperty(navigator, 'standalone', { get:() => true });
  window.fetch = async u => ({ ok:true, status:200, headers:{ get:() => 'audio/mpeg' }, clone() { return this; }, arrayBuffer:async () => new ArrayBuffer(8), text:async () => '<meta name="version" content="11">' });
  Object.defineProperty(window, 'caches', { value:{ open:async () => ({ match:async () => null, put:async () => {} }), keys:async () => [] } });

  /* ----- sound ----- */
  let type = 'auto', tap = false, active = false, music = false, call = false, dark = false, unit = false, fails = 0; const els = [];
  let locked = false, frozen = false, hidAt = 0;
  Object.defineProperty(navigator, 'audioSession', { get:() => ({ get type() { return type; }, set type(v) { type = v; if (v !== 'playback' && v !== 'auto') { unit = false; for (const e of els) e.out = false; } } }) });
  const takes = () => type === 'playback' || type === 'auto';
  function activate() {                               // may our page have the sound for itself?
    if (!takes()) { active = !hidden && !call; return active; }
    if (active) return true; if (call) return false;
    if (hidden && (rules.background === 'never' || rules.background === 'polite' && music)) return false;
    active = true; if (music) { music = false; P.stole.push(wall()); note('MUSIC STOPPED BY US'); } return true;
  }
  class El extends EventTarget {
    constructor(src) { super(); this.paused = true; this.ended = false; this.loop = false; this.blessed = false; this.pos = 0; if (src) this.src = src; els.push(this); }
    set src(v) { this._src = v; this.ended = false; this.pos = 0; } get src() { return this._src; }
    set srcObject(v) { this.stream = v; } get srcObject() { return this.stream; }
    get currentTime() { return this.pos; }
    load() { this.ended = false; this.pos = 0; } removeAttribute() { this._src = ''; }
    play() { if (tap) this.blessed = true; if (!this.blessed) { note('PLAY REFUSED, no tap'); return Promise.reject(Object.assign(Error(), { name:'NotAllowedError' })); }
      if (!this.paused) return Promise.resolve(); this.paused = false; this.ended = false; const got = activate(); if (this.stream) { this.fresh = true; } this.out = got && takes(); if (!got && takes() && !this.stream) window.setTimeout(() => { if (!this.out && !this.paused) { this.paused = true; this.dispatchEvent(new Event('pause')); } }, 200); return Promise.resolve(); }
    pause() { if (this.paused) return; this.paused = true; this.out = false; if (this.stream) unit = false; if (hidden && !els.some(e => !e.paused)) active = false; window.setTimeout(() => this.dispatchEvent(new Event('pause')), 5); }
  }
  window.Audio = El;
  const ctxs = []; class Node_ { constructor(c) { this.context = c; } connect(d) { this.to = d; return d; } disconnect() { this.to = null; } }
  class Param {                                       // loudness on the engine's clock, as the page draws it
    constructor() { this.value = 1; this.ev = []; } add(e) { let i = this.ev.length; while (i && this.ev[i - 1].t > e.t) i--; this.ev.splice(i, 0, e); }
    setValueAtTime(x, t) { this.add({ x, t }); } linearRampToValueAtTime(x, t) { this.add({ x, t, ramp:true }); } setTargetAtTime(x, t, c) { this.add({ x, t, c }); } cancelScheduledValues(t) { this.ev = this.ev.filter(e => e.t < t); }
    at(t) { let v = this.value, last = 0, tgt = null; const ease = u => tgt ? tgt.x + (v - tgt.x) * Math.exp(-(u - tgt.t) / tgt.c) : v;
      for (const e of this.ev) { if (e.t > t) return e.ramp ? v + (e.x - v) * (t - last) / Math.max(1e-9, e.t - last) : ease(t); v = ease(e.t); tgt = null; if (e.c) tgt = e; else v = e.x; last = e.t; } return ease(t); }
  }
  /* where a source leads, and how loud it is there */
  const goal = n => { let d = n.to; for (let i = 0; d && i < 5; i++) { if (d.stream || d.device) return d; d = d.to; } return null; };
  const level = (n, t) => { if (t < n.at || t >= n.end || n.buffer && n.buffer.still) return 0; let v = 1, d = n.to; while (d && !d.stream && !d.device) { v *= Math.abs(d.gain.at(t)); d = d.to; } return v; };
  window.AudioContext = class {
    constructor() { this._s = 'suspended'; this.t = 0; this.srcs = []; this.sampleRate = 48000; this.destination = { device:true }; ctxs.push(this); this.want = tap; if (tap) this.blessed = true; if (tap && activate()) this._s = 'running'; }
    get state() { return this._s; } get currentTime() { return this.t; }
    set_(s) { if (this._s !== s) { this._s = s; window.setTimeout(() => this.onstatechange && this.onstatechange(), 3); } }
    resume() { if (tap) this.blessed = true; if (!this.blessed || !activate()) return new Promise(() => {}); this.set_('running'); return Promise.resolve(); }
    suspend() { this.set_('suspended'); return Promise.resolve(); } close() { this.set_('closed'); return Promise.resolve(); }
    createMediaStreamDestination() { const n = new Node_(this); n.stream = { ctx:this }; return n; }
    createBuffer(c, n, r) { return { still:true, duration:n / r, sampleRate:r, numberOfChannels:c, getChannelData() { this.still = false; return new Float32Array(n); } }; }
    decodeAudioData(b, ok) { const x = { duration:40, sampleRate:4000, numberOfChannels:1, getChannelData:() => new Float32Array(160000) }; ok && ok(x); return Promise.resolve(x); }
    createGain() { const n = new Node_(this); n.gain = new Param(); return n; }
    createBufferSource() { const n = new Node_(this), c = this; n.start = (at = 0) => { n.at = Math.max(at, c.t); n.end = 1e12; c.srcs.push(n); }; n.stop = t => { n.end = Math.min(n.end, Math.max(t, c.t)); }; return n; }
  };
  /* a little time passes: engine clock, output unit, what can be heard */
  function flow(ms) {
    const live = els.find(e => e.stream), c = ctxs.at(-1); let loud = false; const t0 = c ? c.t : 0;
    for (const x of ctxs) if (x._s === 'running') x.t += ms / 1000;
    if (c && live && !live.paused && live.stream.ctx === c && c._s === 'running' && c.srcs.some(n => (goal(n) || {}).stream) && takes() && active && live.fresh) { live.fresh = false; if (rules.lateUnit && hidden && !live.kicked) { live.kicked = true; note('output did not start'); } else unit = true; }
    if (!live || live.paused || !active || !takes()) { unit = false; if (live && live.paused) live.kicked = live.kicked && mono - (live.kickAt || 0) < 3e3; }
    if (c && c._s === 'running') for (const n of c.srcs) { const g = goal(n); if (g && (g.device || unit)) for (let t = t0 + .01; t <= c.t; t += .02) if (level(n, t) > .001) loud = true; }
    if (c) { const fed = c.srcs.filter(n => (goal(n) || {}).stream);                    // Safari stops feeding the stream when nothing is connected any more or the engine stops
      const until = c._s === 'running' && fed.length ? Math.min(c.t, Math.max(...fed.map(n => n.end))) : t0;
      if (until > t0) { c.last = 0; for (let t = until - .05; t < until; t += .001) c.last = Math.max(c.last, fed.reduce((v, n) => v + level(n, t), 0)); c.dry = false; }
      if (unit && live && live.stream.ctx === c && until < c.t - .001 | c._s !== 'running' && !c.dry) { c.dry = true; if (unit && c.last > .0005) { P.buzz.push([wall(), +c.last.toFixed(4)]); note('BUZZ ' + c.last.toFixed(4)); } }
      c.srcs = c.srcs.filter(n => n.end > c.t); }
    for (const e of els) if (!e.paused && !e.stream && e._src && !call && (e.out || !takes())) { e.pos += ms / 1000; if (/^blob/.test(e._src) && !e.loop) { const len = e._src.len || P.len; if (e === els[1] && e.pos > 0.25 && P.spare) loud = loud || e.out; if (e.pos >= (P.spare ? P.len : .2)) { e.paused = true; e.ended = true; e.out = false; } } }
    if (dark && loud) loud = false;
    const l = P.heard; if (loud) { if (l.length && wall() - l.at(-1)[1] < 1500) l.at(-1)[1] = wall(); else { l.push([wall() - ms, wall()]); note('SOUND'); } }
    if (sounding()) P.held += ms;
  }
  /* ----- time ----- */
  async function run(ms) {                            // the phone is awake
    const end = mono + ms;
    while (mono < end) {
      const step = Math.min(hidden ? (loudSoon() ? 100 : 500) : 50, end - mono); mono += step; flow(step);
      if (frozen) continue;
      if (hidden && Math.floor(mono / 1000) === Math.floor((mono - step) / 1000)) continue;       // hidden pages: once a second
      for (const e of q.filter(e => e.at <= mono).sort((a, b) => a.at - b.at || a.id - b.id)) { const i = q.indexOf(e); if (i < 0) continue; if (e.every) e.at = mono + e.every; else q.splice(i, 1); P.ticks++; try { e.f(); } catch (x) { P.errs.push(x.message); } await still(); }
      if (rules.softFreezes && hidden && !sounding() && !frozen && mono - hidAt > 3e4) { frozen = true; note('APP STOPPED BY THE PHONE'); }
    }
  }
  const loudSoon = () => { const c = ctxs.at(-1); return !!c && c._s === 'running' || els.some(e => !e.paused && !e.stream && e._src && !e.loop); };
  const sounding = () => unit || els.some(e => e.out && !e.stream && !e.paused);
  const awake = () => !locked || sounding() || music || call || rules.softAwake && !frozen && els.some(e => !e.paused);   // softAwake: a page that waits quietly keeps the phone from sleeping, as the iPhone's own rule for web sound says (iOS 18.6)
  P.life = async ms => {                              // time passes; a locked phone with nothing playing sleeps
    let rest = ms;
    while (rest > 0) {
      if (awake()) { const s = Math.min(rest, 5000); await run(s); rest -= s; continue; }
      const up = Math.min(rest, between(1500, 9000)); await run(up); rest -= up; if (rest <= 0 || awake()) continue;
      const nap = Math.min(rest, between(rules.nap ? rules.nap[0] : 20e3, rules.nap ? rules.nap[1] : 25 * 6e4)); off += nap; P.slept += nap; rest -= nap;
    }
  };
  P.until = async t => { const ms = +new D(t) - wall(); if (ms > 0) await P.life(ms); };
  P.show = async on => { if (on === !hidden) return; if (on && frozen) { frozen = false; } hidden = !on; hidAt = mono; if (hidden && type === 'ambient') { active = false; if (rules.ambientPauses) for (const e of els) if (e.stream) e.pause(); } document.dispatchEvent(new Event('visibilitychange')); await still(); await run(300); };
  P.lock = async on => { locked = on; if (on) await P.show(false); };
  P.tap = async sel => { tap = true; try { document.querySelector(sel).click(); } finally { tap = false; } await still(); await run(300); };
  P.music = async on => { note(on ? 'music on' : 'music off'); if (on) { music = true; if (takes() && active) interrupt(); } else music = false; await still(); await run(500); };
  P.call = async on => { call = on; note(on ? 'call' : 'call over'); if (on) { P.was = music; music = false; interrupt(); } else if (P.was) music = true; await still(); await run(500); };
  function interrupt() { active = false; unit = false; for (const c of ctxs) if (c._s === 'running') c.set_('interrupted'); for (const e of els) if (!e.paused) { e.paused = true; e.out = false; window.setTimeout(() => e.dispatchEvent(new Event('pause')), 5); } }
  P.state = () => ({ now:new D(wall()).toString().slice(0, 24), type, active, unit, music, hidden, locked, frozen, ctx:ctxs.at(-1) && ctxs.at(-1)._s, live:els.map(e => e.paused ? 'p' : 'on').join(), store:JSON.parse(localStorage.getItem('shabbat-alarm')) });
  P.musicOn = () => music; P.now = wall; P.run = run;
}
module.exports = { phone };
