{
'use strict';
/* How it rings on silent, and stops for certain
   iPhones mute "ringer" sounds on silent but not media, so everything runs through one media track:
   0–1.5 s quiet · 1.5–31.5 s alarm · 31.5–180 s quiet.
   While waiting, the track keeps playing its quiet part, which also keeps the app alive when the
   screen locks. To ring, it jumps to the start. The 30 s limit is in the audio, not in a timer. */
const HEAD = 1.5, END = 31.5, IDLE = 36, LAST = 172, LATE = 90e3;
const SOUNDS = [['sunrise','Sunrise'],['chimes','Chimes'],['harp','Harp'],['bright','Bright'],['classic','Classic']];
const $ = id => document.getElementById(id);
const framed = (() => { try { return self !== top; } catch { return true; } })();
const installed = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;

const store = { time:'08:00', sound:'sunrise', on:false };
try { Object.assign(store, JSON.parse(localStorage.getItem('shabbat-alarm') || '{}')); } catch {}
if (!/^\d\d:\d\d$/.test(store.time)) store.time = '08:00';
if (!SOUNDS.some(s => s[0] === store.sound)) store.sound = 'sunrise';
const save = () => { try { localStorage.setItem('shabbat-alarm', JSON.stringify(store)); } catch {} };

const audio = new Audio();
audio.preload = 'auto';
let mode = 'off';            // off | wait | ring | preview
let testing = false;         // a one-minute trial, any day of the week
let target = null, blocked = false, touched = Date.now(), lock = null, stream = 0;

/* ---------- time ---------- */
function nextRing(from = new Date()) {
  const [h, m] = store.time.split(':').map(Number);
  const at = add => new Date(from.getFullYear(), from.getMonth(), from.getDate() + add, h, m);
  const d = at((6 - from.getDay() + 7) % 7);
  return d > from ? d : at((6 - from.getDay() + 7) % 7 + 7);
}
function clock(el, date) {
  const parts = new Intl.DateTimeFormat(undefined, { hour:'numeric', minute:'2-digit' }).formatToParts(date);
  const half = parts.find(p => p.type === 'dayPeriod');
  const text = parts.filter(p => p.type !== 'dayPeriod').map(p => p.value).join('').trim();
  const key = text + (half ? ' ' + half.value : '');
  if (el.dataset.k === key) return key;
  el.dataset.k = key; el.textContent = text;
  if (half) { const i = document.createElement('i'); i.textContent = half.value; el.append(i); }
  return key;
}
function away(ms) {
  const min = Math.max(1, Math.ceil(ms / 6e4)), d = Math.floor(min / 1440), h = Math.floor(min % 1440 / 60), m = min % 60;
  const n = (v, w) => v + ' ' + w + (v === 1 ? '' : 's');
  if (d) return n(d, 'day') + (h ? ' ' + n(h, 'hour') : '');
  if (h) return n(h, 'hour') + (m ? ' ' + m + ' min' : '');
  return m + ' min';
}

/* ---------- audio ---------- */
const urls = {};
const file = s => 'sounds/' + s + '.mp3';
async function load(s) {
  if (urls[s]) return urls[s];
  const r = await fetch(file(s));
  if (!r.ok) throw Error(r.status);
  return urls[s] = URL.createObjectURL(new Blob([await r.arrayBuffer()], { type:'audio/mpeg' }));
}
function use(s) {
  if (audio.dataset.s === s && !audio.error) return;
  audio.dataset.s = s;
  audio.src = urls[s] || file(s);
}
function seek(t) { try { audio.currentTime = t; } catch {} }
function play() {
  const run = ++stream;
  return audio.play().then(() => { if (run === stream) { blocked = false; draw(); } })
    .catch(e => { if (run === stream && e.name !== 'AbortError') { blocked = true; draw(); } });
}
const ringing = () => audio.currentTime < END;

function arm() { store.on = true; save(); testing = false; wait(nextRing()); }
function test() {
  if (testing) { testing = false; return quiet(); }
  const at = new Date(Date.now() + 6e4), real = store.on ? nextRing() : null;
  if (real && real <= at) return;                     // the real alarm is about to ring anyway
  testing = true; wait(at);
}
function wait(at) {
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch {}
  target = at; mode = 'wait'; blocked = false; touched = Date.now();
  use(store.sound); seek(IDLE); play(); media(); awake(); draw();
}
function disarm() {
  store.on = false; save(); testing = false;
  mode = 'off'; target = null; blocked = false; stream++;
  audio.pause(); sleep(); media(); draw();
}
let began = 0;
function ring() { mode = 'ring'; began = Date.now(); seek(0); play(); media(); draw(); }
function quiet() {                                   // after ringing or a preview
  if (mode === 'ring') testing = false;
  if (store.on || testing) { if (!testing) target = nextRing(); mode = 'wait'; seek(IDLE); if (audio.paused) play(); }
  else { mode = 'off'; target = null; blocked = false; stream++; audio.pause(); sleep(); }
  media(); draw();
}
function preview(s) {
  if (mode === 'preview' && audio.dataset.s === s && s === store.sound) return quiet();
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch {}
  store.sound = s; save();
  mode = 'preview'; began = Date.now(); use(s); seek(HEAD - .1); play(); draw();
}

function tick() {
  const now = Date.now();
  if (target && now >= target && mode !== 'ring') {
    if (now - target < LATE) ring(); else { testing = false; quiet(); }   // never ring late
  }
  if (mode === 'ring' || mode === 'preview') {
    if (!audio.seeking && audio.currentTime >= END && now - began > 1000 || now - began > 33e3) quiet();
  } else if (mode === 'wait') {
    if (audio.paused) { if (!blocked || now % 5000 < 300) play(); }
    else if (!audio.seeking && audio.readyState && (ringing() || audio.currentTime > LAST)) seek(IDLE);
  }
  draw();
}
setInterval(tick, 250);
audio.addEventListener('timeupdate', tick);           // keeps running when timers slow down
audio.addEventListener('ended', () => { if (mode === 'wait') { seek(IDLE); play(); } else if (mode !== 'off') quiet(); });
audio.addEventListener('pause', () => { if (mode === 'wait' && !audio.ended) setTimeout(() => mode === 'wait' && audio.paused && play(), 400); });

function media() {                                    // lock screen
  const ms = navigator.mediaSession; if (!ms) return;
  try {
    ms.metadata = mode === 'off' ? null : new MediaMetadata({ title:'Saturday ' + clock($('time'), pickDate()), artist:'Shabbat Alarm',
      artwork:[{ src:new URL('icons/icon-512.png', location.href).href, sizes:'512x512', type:'image/png' }] });
    ms.setActionHandler('play', () => mode !== 'off' && play());
    ms.setActionHandler('pause', () => { if (mode === 'ring' || mode === 'preview') quiet(); else if (mode === 'wait') play(); });
  } catch {}
}

/* ---------- screen ---------- */
async function awake() {
  try { if (!lock && navigator.wakeLock && !document.hidden) { lock = await navigator.wakeLock.request('screen');
    lock.addEventListener('release', () => lock = null); if (mode === 'off') sleep(); } } catch {}
}
function sleep() { try { lock && lock.release(); } catch {} lock = null; }
document.addEventListener('visibilitychange', () => { if (!document.hidden) { touched = Date.now(); if (mode !== 'off') { awake(); if (audio.paused) play(); } tick(); } });

const pickDate = () => { const [h, m] = store.time.split(':').map(Number); return new Date(2026, 0, 3, h, m); };
const put = (id, t) => { if ($(id).textContent !== t) $(id).textContent = t; };
function draw() {
  const live = store.on && mode !== 'off' && !blocked, trial = testing && !blocked;
  document.body.className = live ? 'on' : 'off';
  const t = clock($('time'), pickDate());
  put('testState', testing ? 'Cancel' : 'Rings in 1 min');
  put('status', trial && target ? 'Test in ' + Math.max(0, Math.ceil((target - Date.now()) / 1000)) + ' sec' : live && target ? 'Rings in ' + away(target - Date.now()) : store.on ? 'Not running' : 'Off');
  put('power', live ? 'On' : 'Turn on');
  $('power').setAttribute('aria-pressed', live);
  put('soundName', SOUNDS.find(s => s[0] === store.sound)[1]);
  put('autoTime', t);
  put('note', trial ? 'Set to silent, volume up, lock the phone.' : live ? 'Plug in, volume up, leave this open.' : !installed && !framed && /iP(hone|ad|od)/.test(navigator.userAgent) ? 'Tap Share, then Add to Home Screen.' : '');
  for (const b of $('list').children) b.setAttribute('aria-checked', b.dataset.s === store.sound);
  $('ring').hidden = mode !== 'ring';
  if (mode === 'ring') clock($('ringTime'), new Date());
  const night = live && !testing && mode === 'wait' && Date.now() - touched > 20e3 && !document.querySelector('dialog[open]');
  $('night').hidden = !night;
  if (night) {
    const d = new Date(), k = d.getMinutes(); clock($('nightTime'), d); put('nightAlarm', 'Alarm ' + t);
    $('night').firstElementChild.style.transform = `translate(${k % 5 * 6 - 12}px,${k % 7 * 14 - 42}px)`;   // protects the display
  }
}

/* ---------- controls ---------- */
$('list').innerHTML = SOUNDS.map(([id, name]) => `<button type="button" role="radio" data-s="${id}">${name}<svg viewBox="0 0 24 24" fill="none" stroke="#ff8d7a" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 13l5 5L20 6"/></svg></button>`).join('');
$('list').addEventListener('click', e => { const b = e.target.closest('button'); if (b) preview(b.dataset.s); });
$('power').addEventListener('click', () => document.body.className === 'on' ? disarm() : arm());
$('stop').addEventListener('click', quiet);
$('test').addEventListener('click', test);
$('pick').value = store.time;
$('pick').addEventListener('click', () => { try { $('pick').showPicker(); } catch {} });
$('pick').addEventListener('input', () => {
  if (!$('pick').value) { $('pick').value = store.time; return; }
  store.time = $('pick').value.slice(0, 5); save();
  if (store.on && !testing) target = nextRing();
  media(); draw();
});
for (const [b, d] of [['openSounds','sounds'],['openAuto','auto']]) $(b).addEventListener('click', () => $(d).showModal());
for (const d of document.querySelectorAll('dialog')) {
  d.addEventListener('click', e => { if (e.target === d && e.offsetY < 0 || e.target.className === 'done') d.close(); });
  d.addEventListener('close', () => { touched = Date.now(); if (mode === 'preview') quiet(); });
}
/* Reopened while set: iPhones need one touch before sound may start, so any touch will do. */
document.addEventListener('click', e => {
  touched = Date.now();
  if (store.on && (mode === 'off' || blocked) && !e.target.closest('#power,#list,#stop,#clock')) arm();
}, true);
document.addEventListener('pointerdown', () => { touched = Date.now(); }, true);

let clip = null;
const clipName = () => 'Shabbat Alarm.mp3';
$('openAuto').hidden = framed;
$('openAuto').addEventListener('click', async () => {
  clip = null;
  try { const r = await fetch('sounds/' + store.sound + '-30.mp3'); if (r.ok) clip = new File([await r.blob()], clipName(), { type:'audio/mpeg' }); } catch {}
});
$('save').addEventListener('click', async () => {
  try { if (clip && navigator.canShare && navigator.canShare({ files:[clip] })) return await navigator.share({ files:[clip] }); }
  catch (e) { if (e.name === 'AbortError') return; }
  const a = document.createElement('a');
  a.href = clip ? URL.createObjectURL(clip) : 'sounds/' + store.sound + '-30.mp3'; a.download = clipName(); a.click();
});

/* ---------- start ---------- */
draw();
use(store.sound);
load(store.sound).then(u => { if (mode === 'off') { audio.src = u; audio.dataset.s = store.sound; } }).catch(() => {})
  .then(() => Promise.allSettled(SOUNDS.map(s => load(s[0]))));
if (!framed && 'serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
}
