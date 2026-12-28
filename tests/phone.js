/* A model of the iPhone inside the page: its own clock, sleep, locked screen, other apps' music, calls, and the rules for sound.
   Lets the real app run through weeks in seconds.
   Safari's part (which player may start, what a call does to it, when a silent page is stopped) follows WebKit's source, branch of Safari 18.6.
   The phone's part is not public, so `rules` holds the variants:
     background       may an app that nobody sees take the sound? 'free' always; 'polite' if nothing else plays; 'warm' only within 10 s
                      after it last had it, or when the phone itself says that the other one is done; 'never'
     noAmbientBehind  the shared way (ambient) gets no sound at all in the background;   callAmbient  it does even during a call
     lateUnit         an output started in the background does not run at the first try;   ambientPauses  leaving the app pauses it in ambient
     softFreezes      the phone stops an app that waits without real sound;   softAwake  such an app keeps the phone from sleeping
     stopsOnAmbient   the output stops by itself when the app changes to ambient;   tells  music apps say when they are done
     frees            Safari never stops a silent page (older model) */
function phone({ start, rules, store, seed }) {
  const D = window.Date; let mono = 0, off = +new D(start); const wall = () => Math.round(mono + off);
  let rnd = seed || 1; const rand = () => (rnd = (rnd * 16807) % 2147483647) / 2147483647, between = (a, b) => a + rand() * (b - a);
  const q = []; let seq = 0, hidden = false; const P = window.P = { errs:[], log:[], heard:[], stole:[], buzz:[], cuts:[], held:0, slept:0, ticks:0, refused:0, rand, between };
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
  const V = window.PV || 12;
  window.fetch = async u => ({ ok:true, status:200, headers:{ get:() => 'audio/mpeg' }, clone() { return this; }, arrayBuffer:async () => new ArrayBuffer(8), text:async () => `<meta name="version" content="${V}">` });
  Object.defineProperty(window, 'caches', { value:{ open:async () => ({ match:async () => null, put:async () => {} }), keys:async () => [] } });

  /* ----- the phone's sound -----
     type: what the page asked for;  real: what the phone gave it;  active: we have the sound (alone, or mixed with others in ambient)
     away: the phone has said that somebody else took the sound, and not yet that it is over */
  let type = 'auto', real = 'ambient', tap = false, active = false, music = false, call = false, unit = false, away = false, heldAt = -1e9; const els = [], ctxs = [];
  let locked = false, frozen = false, hidAt = 0, quietAt = 0, soundAt = 0;
  const alone = t => t === 'playback' || t === 'auto', loud = () => real === 'playback';
  function allowed(t) {
    if (call) return !alone(t) && !!rules.callAmbient;
    if (!hidden) return true;
    if (!alone(t)) return !rules.noAmbientBehind;
    const r = rules.background; return r === 'free' || r === 'polite' && !music || r === 'warm' && mono - heldAt < 1e4;
  }
  function have() { active = true; if (loud()) { heldAt = mono; if (music) { music = false; P.stole.push(wall()); note('MUSIC STOPPED BY US'); } } }
  function activate(blessed) {                        // setActive(YES)
    if (active) return true; if (blessed ? call : !allowed(type)) { P.refused++; return false; }
    real = alone(type) ? 'playback' : 'ambient'; have(); if (away) { away = false; window.setTimeout(() => over(true), 0); } return true;
  }
  function setType(v) {                               // setCategory
    type = v; const next = alone(v) ? 'playback' : 'ambient'; if (next === real) return;
    if (!active) { real = next; return; }
    if (next === 'playback' && !allowed(v)) { note('the phone leaves us in ambient'); return; }            // and says nothing
    real = next; if (loud()) have(); else { for (const e of els) e.out = false; if (rules.stopsOnAmbient) unit = false; if (hidden && rules.noAmbientBehind) lose(); }
  }
  function lose() { active = false; unit = false; for (const e of els) e.out = false; }
  Object.defineProperty(navigator, 'audioSession', { get:() => ({ get type() { return type; }, set type(v) { setType(v); } }) });

  /* ----- Safari's list of players: every <audio> and every AudioContext, each with a state of its own (st) -----
     Before one starts, the phone is asked for the sound only if something plays already. When it has started, the phone is asked again
     and a "no" is ignored: the element then counts as playing, and keeps the page alive, although nobody hears it. */
  let broken = false; const players = () => [...els, ...ctxs.filter(c => c._s !== 'closed')], sounds = x => !(x instanceof El) || !x.muted && !!(x.stream || x._src);
  function may(x) {
    if (players().some(y => y.st === 'playing' && sounds(y)) && !activate()) { if (x.st === 'interrupted') x.back = 'playing'; return false; }
    if (broken) over(false); x.back = x.st = 'playing'; return true;
  }
  function over(resume) {                             // the interruption has ended, for Safari
    broken = false;
    for (const x of players()) { if (!x.cut) continue; x.cut = 0; x.st = x.back; x.back = 'idle'; const go = resume && x.st === 'playing';
      if (x instanceof El) { if (go && x.paused && !x.ended) x.play(); } else if (go) x.resume(); else x.set_('suspended'); }
  }
  function interrupt() {                              // somebody else takes the sound
    if (!active) return; lose(); if (away) return; away = broken = true;
    for (const x of players()) { if (x.cut) continue; x.cut = 1; x.back = x.st; x.st = 'interrupted';
      if (!(x instanceof El)) x.set_('interrupted'); else if (!x.paused) { x.paused = true; window.setTimeout(() => x.dispatchEvent(new Event('pause')), 5); } }
  }
  function done(resume) {                             // the phone says: the other one is done, go on
    if (!away) return; const l = els.find(e => e.stream && !e.paused && e.stream.track.on);
    if (l && activate(true)) { l.fresh = true; note('the phone gives the sound back'); }                    // Safari starts the output again by itself
    if (away) { away = false; over(resume); }
  }
  /* sound files made by the page: how long, and is there anything to hear */
  const files = {}; let nf = 0; window.Blob = class extends Blob { constructor(a, o) { super(a, o); this.raw = a[0]; } };
  URL.createObjectURL = b => { const id = 'blob:model/' + ++nf, v = b.raw instanceof ArrayBuffer ? new DataView(b.raw) : null; let loudest = 0;
    if (v) for (let i = 44; i + 1 < v.byteLength; i += 2 * 97) loudest = Math.max(loudest, Math.abs(v.getInt16(i, true)));
    files[id] = { len:v ? (v.byteLength - 44) / 2 / v.getUint32(24, true) : 0, heard:loudest > 300 }; return id; }; URL.revokeObjectURL = () => {};
  class El extends EventTarget {
    constructor(src) { super(); this.paused = true; this.ended = false; this.loop = false; this.blessed = false; this.pos = 0; this.st = this.back = 'idle'; this.cut = 0; if (src) this.src = src; els.push(this); }
    set src(v) { this._src = v; this.ended = false; this.pos = 0; } get src() { return this._src; }
    set srcObject(v) { this.stream = v; } get srcObject() { return this.stream; }
    get currentTime() { return this.pos; }
    load() { this.ended = false; this.pos = 0; } removeAttribute() { this._src = ''; }
    play() { if (tap) this.blessed = true; if (!this.blessed) { note('PLAY REFUSED, no tap'); return Promise.reject(Object.assign(Error(), { name:'NotAllowedError' })); }
      if (!this.paused) return Promise.resolve(); if (!may(this)) return new Promise(() => {});
      this.paused = false; this.ended = false; const got = activate(); if (this.stream) this.fresh = true; this.out = got && loud(); return Promise.resolve(); }
    pause() { if (this.st === 'interrupted') { this.back = 'paused'; return; } if (this.paused) return; this.paused = true; this.st = 'paused'; this.out = false; if (this.stream) unit = false; window.setTimeout(() => this.dispatchEvent(new Event('pause')), 5); }
  }
  window.Audio = El;
  class Node_ { constructor(c) { this.context = c; } connect(d) { this.to = d; return d; } disconnect() { this.to = null; } }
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
    constructor() { this._s = 'suspended'; this.t = 0; this.srcs = []; this.sampleRate = 48000; this.destination = { device:true }; this.st = this.back = 'idle'; this.cut = 0; ctxs.push(this); if (tap) { this.blessed = true; if (may(this) && activate()) this._s = 'running'; } }
    get state() { return this._s; } get currentTime() { return this.t; }
    set_(s) { if (this._s !== s && this._s !== 'closed') { this._s = s; window.setTimeout(() => this.onstatechange && this.onstatechange(), 3); } }
    resume() { if (tap) this.blessed = true; if (!this.blessed || !may(this)) return new Promise(() => {}); if (!activate()) return Promise.reject(Object.assign(Error(), { name:'InvalidStateError' })); this.set_('running'); return Promise.resolve(); }
    suspend() { if (this.st === 'interrupted') { this.back = 'paused'; return new Promise(() => {}); } this.st = 'paused'; this.set_('suspended'); return Promise.resolve(); } close() { this.st = 'idle'; this.set_('closed'); return Promise.resolve(); }
    createMediaStreamDestination() { const c = this, n = new Node_(this), track = { on:true, get enabled() { return this.on; }, set enabled(v) { if (this.on === !!v) return; this.on = !!v; const l = els.find(e => e.stream === n.stream); if (!v) { if (unit && l) note('output stops'); unit = false; } else if (l && !l.paused) l.fresh = true; } }; n.stream = { ctx:c, track, getAudioTracks:() => [track] }; return n; }
    createBuffer(c, n, r) { return { still:true, duration:n / r, sampleRate:r, numberOfChannels:c, getChannelData() { this.still = false; return new Float32Array(n); } }; }
    decodeAudioData(b, ok) { const x = { duration:40, sampleRate:4000, numberOfChannels:1, getChannelData:() => new Float32Array(160000).fill(.5) }; ok && ok(x); return Promise.resolve(x); }
    createGain() { const n = new Node_(this); n.gain = new Param(); return n; }
    createBufferSource() { const n = new Node_(this), c = this; n.start = (at = 0) => { n.at = Math.max(at, c.t); n.end = 1e12; c.srcs.push(n); }; n.stop = t => { n.end = Math.min(n.end, Math.max(t, c.t)); }; return n; }
  };
  /* a little time passes: engine clock, output unit, what can be heard */
  function flow(ms) {
    const live = els.find(e => e.stream), c = ctxs.at(-1), t0 = c ? c.t : 0; let ringing = false; if (active && loud()) heldAt = mono;
    for (const x of ctxs) if (x._s === 'running' && active) x.t += ms / 1000;
    if (live && live.paused) live.kicked = live.kicked && mono - (live.kickAt || 0) < 3e3;
    if (!live || live.paused || !live.stream.track.on || !active) unit = false;
    else if (live.fresh && live.stream.ctx === c && c._s === 'running' && c.srcs.some(n => (goal(n) || {}).stream)) { live.fresh = false; if (rules.lateUnit && hidden && !live.kicked) { live.kicked = true; live.kickAt = mono; note('output did not start'); } else unit = true; }
    if (c && c._s === 'running' && active) for (const n of c.srcs) { const g = goal(n); if (g && (g.device || unit) && loud()) for (let t = t0 + .01; t <= c.t; t += .02) if (level(n, t) > .001) ringing = true; }
    if (c) { const fed = c.srcs.filter(n => (goal(n) || {}).stream);                    // Safari stops feeding the stream when nothing is connected any more or the engine stops
      const until = c._s === 'running' && fed.length ? Math.min(c.t, Math.max(...fed.map(n => n.end))) : t0;
      if (until > t0) { c.last = 0; for (let t = until - .05; t < until; t += .001) c.last = Math.max(c.last, fed.reduce((v, n) => v + level(n, t), 0)); c.dry = false; }
      if (unit && live.stream.ctx === c && (until < c.t - .001 || c._s !== 'running') && !c.dry) { c.dry = true; if (c.last > .0005) { P.buzz.push([wall(), +c.last.toFixed(4)]); note('BUZZ ' + c.last.toFixed(4)); } }
      c.srcs = c.srcs.filter(n => n.end > c.t); }
    for (const e of els) if (!e.paused && !e.stream && files[e._src] && !call && active) { const x = files[e._src]; if (!e.out && loud()) e.out = true; e.pos += ms / 1000; if (x.heard && e.out) ringing = true; if (!e.loop && e.pos >= x.len) { e.paused = true; e.ended = true; e.out = false; e.st = 'paused'; } }
    const l = P.heard; if (ringing) { if (l.length && wall() - l.at(-1)[1] < 1500) l.at(-1)[1] = wall(); else { l.push([wall() - ms, wall()]); note(els.some(e => e.out && !e.paused && (files[e._src] || {}).heard) ? 'SOUND from the file' : 'SOUND'); } }
    if (sounding()) { P.held += ms; soundAt = mono; }
    if (!hidden || els.some(e => !e.paused && sounds(e))) quietAt = mono;                  // the last moment at which Safari had a reason to keep the page running
  }
  /* ----- time ----- */
  async function run(ms) {                            // the phone is awake
    const end = mono + ms;
    while (mono < end) {
      const step = Math.min(hidden ? (busy() ? 100 : 500) : 50, end - mono); mono += step; flow(step); if (P.peek) P.peek();
      if (!frozen && hidden && !rules.frees && mono - quietAt > 1e4) { frozen = true; note('SAFARI STOPS THE PAGE'); }
      if (!frozen && rules.softFreezes && hidden && mono - Math.max(hidAt, soundAt) > 3e4) { frozen = true; note('APP STOPPED BY THE PHONE'); }
      if (frozen) continue;
      if (hidden && Math.floor(mono / 1000) === Math.floor((mono - step) / 1000)) continue;       // hidden pages: once a second
      for (const e of q.filter(e => e.at <= mono).sort((a, b) => a.at - b.at || a.id - b.id)) { const i = q.indexOf(e); if (i < 0) continue; if (e.every) e.at = mono + e.every; else q.splice(i, 1); P.ticks++; try { e.f(); } catch (x) { P.errs.push(x.message); } await still(); }
    }
  }
  const busy = () => { const c = ctxs.at(-1); return !!c && c._s === 'running' && active || els.some(e => !e.paused && !e.stream && e._src && !e.loop); };
  const sounding = () => unit || els.some(e => e.out && !e.stream && !e.paused);
  const awake = () => !locked || sounding() || music || call || rules.softAwake && !frozen && els.some(e => !e.paused);   // softAwake: as the iPhone's own rule for web sound says (iOS 18.6)
  P.life = async ms => {                              // time passes; a locked phone with nothing playing sleeps
    let rest = ms;
    while (rest > 0) {
      if (awake()) { const s = Math.min(rest, 5000); await run(s); rest -= s; continue; }
      const up = Math.min(rest, between(1500, 9000)); await run(up); rest -= up; if (rest <= 0 || awake()) continue;
      const nap = Math.min(rest, between(rules.nap ? rules.nap[0] : 20e3, rules.nap ? rules.nap[1] : 25 * 6e4)); off += nap; P.slept += nap; rest -= nap;
    }
  };
  P.until = async t => { const ms = +new D(t) - wall(); if (ms > 0) await P.life(ms); };
  P.show = async on => { if (on === !hidden) return; if (on && frozen) frozen = false; quietAt = mono; hidden = !on; hidAt = mono;
    if (hidden && !loud()) { if (rules.noAmbientBehind) lose(); if (rules.ambientPauses) for (const e of els) if (e.stream) e.pause(); }
    document.dispatchEvent(new Event('visibilitychange')); await still(); await run(300); };
  P.lock = async on => { locked = on; if (on) await P.show(false); };
  P.tap = async sel => { tap = true; try { document.querySelector(sel).click(); } finally { tap = false; } await still(); await run(300); };
  P.music = async on => { note(on ? 'music on' : 'music off'); if (on) { if (loud()) interrupt(); music = true; } else { music = false; if (rules.tells) done(true); } await still(); await run(500); };
  P.voice = async ms => { note('voice message'); if (loud()) interrupt(); music = true; await still(); await P.life(ms); if (music) { music = false; note('voice message over'); done(true); } await still(); await run(500); };
  P.call = async on => { call = on; note(on ? 'call' : 'call over'); if (on) { P.was = music; music = false; interrupt(); } else if (P.was) music = true; else done(true); await still(); await run(500); };
  P.state = () => ({ now:new D(wall()).toString().slice(0, 24), type, real, active, unit, music, hidden, locked, frozen, ctx:ctxs.at(-1) && ctxs.at(-1)._s, live:els.map(e => e.paused ? 'p' : 'on').join(), store:JSON.parse(localStorage.getItem('shabbat-alarm')) });
  P.players = () => players().map(x => (x instanceof El ? 'a' : 'c') + ':' + x.st.slice(0, 2) + (x.cut ? '!' + x.back.slice(0, 2) : '') + (x.fresh ? 'F' : '') + (x.kicked ? 'K' : '')).join();
  P.musicOn = () => music; P.now = wall; P.run = run;
}
module.exports = { phone };
