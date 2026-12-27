{
'use strict';
/* Two players.
   hush: true digital silence on a loop. iPhones mute "ringer" sounds on silent but not media, and a page
         that is playing media stays alive when the screen locks. It holds no alarm, so nothing can be heard early.
   bell: the alarm, a file exactly 30 s long, so it ends by itself. It only plays at the set time, in a test or a preview. */
const RING = 30e3, LATE = 90e3, KEY = 'shabbat-alarm';
const SOUNDS = [['sunrise','Sunrise'],['chimes','Chimes'],['harp','Harp'],['bright','Bright'],['classic','Classic']];
const DAYS = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
const $ = id => document.getElementById(id);
const framed = (() => { try { return self !== top; } catch { return true; } })();
const installed = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;

/* ---------- saved data: alarms = [{ id, time:'08:00', days:[6], on, at }]; no days = once, at = when ---------- */
const valid = t => /^([01]\d|2[0-3]):[0-5]\d$/.test(t);
let store = {};
try { store = JSON.parse(localStorage.getItem(KEY)) || {}; } catch {}
if (!Array.isArray(store.alarms)) {                   // earlier version: one Saturday time
  store = { sound:store.sound, alarms:[{ id:1, time:valid(store.time) ? store.time : '08:00', days:[6], on:!!store.on }] };
}
store.alarms = store.alarms.filter(a => a && valid(a.time) && Array.isArray(a.days));
if (!SOUNDS.some(s => s[0] === store.sound)) store.sound = 'sunrise';
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch {} };

const hush = new Audio('sounds/silent.mp3'), bell = new Audio();
hush.loop = true; hush.preload = bell.preload = 'auto';
let mode = 'off';            // off | wait | ring | preview
let testing = false;         // a one-minute trial
let ready = false, spare = false;   // bell may start without a tap · hush is standing in for bell
let target = null, blocked = false, touched = Date.now(), lock = null, stream = 0, began = 0, update = false;

/* ---------- time ---------- */
function upcoming(time, days, from = new Date()) {
  const [h, m] = time.split(':').map(Number);
  for (let i = 0; i < 9; i++) {
    const d = new Date(from.getFullYear(), from.getMonth(), from.getDate() + i, h, m);
    if (d > from && (!days.length || days.includes(d.getDay()))) return +d;
  }
}
const nextOf = a => a.days.length ? upcoming(a.time, a.days) : a.at;
function switchOn(a, on) { a.on = on; if (on && !a.days.length) a.at = upcoming(a.time, []); else delete a.at; }
function next() {
  const now = Date.now(); let changed = false;
  for (const a of store.alarms) if (a.on && !a.days.length && !(a.at > now)) { a.on = false; delete a.at; changed = true; }
  if (changed) save();
  const all = store.alarms.filter(a => a.on).map(nextOf);
  return all.length ? Math.min(...all) : null;
}
const anyOn = () => store.alarms.some(a => a.on);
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
const dateOf = time => { const [h, m] = time.split(':').map(Number); return new Date(2026, 0, 3, h, m); };
const say = d => clock(document.createElement('span'), d);
function away(ms) {
  const min = Math.max(1, Math.ceil(ms / 6e4)), d = Math.floor(min / 1440), h = Math.floor(min % 1440 / 60), m = min % 60;
  const n = (v, w) => v + ' ' + w + (v === 1 ? '' : 's');
  if (d) return n(d, 'day') + (h ? ' ' + n(h, 'hour') : '');
  if (h) return n(h, 'hour') + (m ? ' ' + m + ' min' : '');
  return m + ' min';
}
function repeat(days) {
  const s = [...days].sort().join('');
  if (!s) return 'Once';
  if (s === '0123456') return 'Every day';
  if (s === '12345') return 'Weekdays';
  return days.length === 1 ? 'Every ' + DAYS[days[0]] : [...days].sort().map(d => DAYS[d].slice(0, 3)).join(', ');
}

/* ---------- audio ---------- */
const urls = {};
const file = s => 'sounds/' + s + (s === 'silent' ? '' : '-30') + '.mp3';
async function load(s) {
  if (urls[s]) return urls[s];
  const r = await fetch(file(s));
  if (!r.ok) throw Error(r.status);
  return urls[s] = URL.createObjectURL(new Blob([await r.arrayBuffer()], { type:'audio/mpeg' }));
}
function use(s) {
  if (bell.dataset.s === s && !bell.error) return;
  bell.dataset.s = s; bell.src = urls[s] || file(s);
}
function unlock() {                                   // inside a tap: lets bell start by itself later; makes no sound
  if (ready || mode === 'ring' || mode === 'preview' || navigator.userActivation && !navigator.userActivation.isActive) return;
  bell.muted = true; bell.play().catch(() => {}); bell.pause(); bell.muted = false; ready = true;
}
function session() { try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch {} }
function calm() { hush.src = urls.silent || file('silent'); }
function stay() {                                     // play silence
  const run = ++stream; if (hush.error) calm();
  hush.play().then(() => { if (run === stream) { blocked = false; draw(); } })
    .catch(e => { if (run === stream && e.name !== 'AbortError') { blocked = true; draw(); } });
}
function sound() { began = Date.now(); try { bell.currentTime = 0; } catch {} bell.play().catch(() => {}); }
function silence() {
  bell.pause(); try { bell.currentTime = 0; } catch {}
  if (spare) { spare = false; hush.pause(); hush.loop = true; calm(); }
}

function wait(at) {                                   // call from a tap: iPhones need one before sound may start
  session(); use(store.sound); unlock(); target = at; touched = Date.now();
  if (mode !== 'wait' || hush.paused) { mode = 'wait'; blocked = true; stay(); awake(); }   // shown as running only once it really is
  media(); draw();
}
function halt() { mode = 'off'; target = null; blocked = false; stream++; silence(); hush.pause(); sleep(); media(); draw(); refresh(); }
/* Bring the player in line with the switches. */
function sync() {
  save();
  if (testing || mode === 'ring' || mode === 'preview') return draw();
  const at = next();
  at ? wait(at) : halt();
}
function test() {
  if (testing) { testing = false; return settle(); }
  const at = Date.now() + 6e4, real = next();
  if (real && real <= at) return;                     // a real alarm is about to ring anyway
  testing = true; wait(at);
}
function ring() { mode = 'ring'; use(store.sound); sound(); media(); draw(); }
function settle() {                                   // after ringing, a preview or a test
  if (mode === 'ring') testing = false;
  if (!testing) target = next();
  silence();
  if (!target) return halt();
  mode = 'wait'; if (hush.paused) stay(); awake(); media(); draw();
}
function preview(s) {
  if (mode === 'preview' && s === store.sound) return settle();
  session(); store.sound = s; save();
  mode = 'preview'; use(s); sound(); ready = true; draw();
}

function tick() {
  const now = Date.now();
  if (target && now >= target && mode !== 'ring') {
    if (now - target < LATE) ring(); else { testing = false; settle(); }   // never ring late
  }
  if (mode === 'ring' || mode === 'preview') {
    const t = now - began;
    if (t > RING + 500) settle();
    else if (mode === 'ring' && !spare && !bell.ended && t > 700 && bell.paused) bell.play().catch(() => {});
    if (mode === 'ring' && !spare && t > 2500 && !bell.currentTime) {   // bell refused to start: ring through hush, already playing
      spare = true; hush.loop = false; hush.src = urls[store.sound] || file(store.sound); hush.play().catch(() => {});
    }
  } else if (mode === 'wait' && hush.paused && (!blocked || now % 5000 < 300)) stay();
  draw();
}
setInterval(tick, 250);
hush.addEventListener('timeupdate', tick);            // keeps running when timers slow down
bell.addEventListener('timeupdate', tick);
bell.addEventListener('ended', () => { if (mode === 'ring' || mode === 'preview') settle(); });
hush.addEventListener('ended', () => { if (spare) settle(); });
hush.addEventListener('pause', () => { if (mode === 'wait') setTimeout(() => mode === 'wait' && hush.paused && stay(), 400); });

function media() {                                    // lock screen
  const ms = navigator.mediaSession; if (!ms) return;
  try {
    ms.metadata = mode === 'off' ? null : new MediaMetadata({ title:target ? 'Next ' + say(target) : 'Alarm', artist:'Shabbat Alarm',
      artwork:[{ src:new URL('icons/icon-512.png', location.href).href, sizes:'512x512', type:'image/png' }] });
    ms.setActionHandler('play', () => mode === 'wait' && stay());
    ms.setActionHandler('pause', () => { if (mode === 'ring' || mode === 'preview') settle(); else if (mode === 'wait') stay(); });
  } catch {}
}

/* ---------- screen ---------- */
async function awake() {
  try { if (!lock && navigator.wakeLock && !document.hidden) { lock = await navigator.wakeLock.request('screen');
    lock.addEventListener('release', () => lock = null); if (mode === 'off') sleep(); } } catch {}
}
function sleep() { try { lock && lock.release(); } catch {} lock = null; }

const put = (id, t) => { if ($(id).textContent !== t) $(id).textContent = t; };
function draw() {
  const live = mode !== 'off' && !blocked, on = anyOn(), trial = testing && !blocked;
  for (const li of $('alarms').children) {
    const a = store.alarms.find(x => x.id === +li.dataset.id); if (!a) continue;
    clock(li.querySelector('.t'), dateOf(a.time));
    const w = li.querySelector('.when'), text = repeat(a.days) + (a.on && live ? ' · in ' + away(nextOf(a) - Date.now()) : '');
    if (w.textContent !== text) w.textContent = text;
    li.className = a.on ? '' : 'no'; li.querySelector('.switch').setAttribute('aria-checked', a.on);
  }
  $('empty').hidden = store.alarms.length > 0;
  $('start').hidden = !on || live;
  put('status', trial && target ? 'Test in ' + Math.max(0, Math.ceil((target - Date.now()) / 1000)) + ' sec' : on && live ? 'Alarms are running' : '');
  put('note', trial ? 'Set to silent, volume up, lock the phone.' : on && live ? 'Plug in, volume up, leave this open.'
    : !installed && !framed && /iP(hone|ad|od)/.test(navigator.userAgent) ? 'Tap Share, then Add to Home Screen.' : '');
  put('testState', testing ? 'Cancel' : 'Rings in 1 min');
  put('soundName', SOUNDS.find(s => s[0] === store.sound)[1]);
  for (const b of $('list').children) b.setAttribute('aria-checked', b.dataset.s === store.sound);
  $('ring').hidden = mode !== 'ring';
  if (mode === 'ring') clock($('ringTime'), new Date());
  const night = live && !testing && mode === 'wait' && Date.now() - touched > 60e3 && !document.querySelector('dialog[open]');
  $('night').hidden = !night;
  if (night) {
    const d = new Date(), k = d.getMinutes(); clock($('nightTime'), d); put('nightAlarm', 'Next ' + say(target));
    $('night').firstElementChild.style.transform = `translate(${k % 5 * 6 - 12}px,${k % 7 * 14 - 42}px)`;   // protects the display
  }
}
function list() {
  store.alarms.sort((a, b) => a.time < b.time ? -1 : a.time > b.time ? 1 : a.id - b.id);
  $('alarms').innerHTML = store.alarms.map(a => `<li data-id="${+a.id}"><button class="open" type="button" aria-label="Edit alarm"><span class="t"></span><span class="when"></span></button><button class="switch" type="button" role="switch" aria-label="Alarm on"></button></li>`).join('');
}

/* ---------- edit an alarm ---------- */
let draft = null;
$('days').innerHTML = DAYS.map((d, i) => `<button type="button" data-d="${i}" aria-label="${d}">${d.slice(0, 2)}</button>`).join('');
function form() {
  clock($('time'), dateOf(draft.time));
  for (const b of $('days').children) b.setAttribute('aria-pressed', draft.days.includes(+b.dataset.d));
  put('daysText', repeat(draft.days));
}
function edit(a) {
  draft = a ? { ...a, days:[...a.days] } : { id:0, time:'08:00', days:[6] };
  put('eh', a ? 'Edit alarm' : 'New alarm'); $('remove').hidden = !a;
  $('remove').className = ''; put('remove', 'Delete alarm');
  $('pick').value = draft.time; form(); $('edit').showModal();
}
$('add').addEventListener('click', () => edit());
$('alarms').addEventListener('click', e => {
  const li = e.target.closest('li'); if (!li) return;
  const a = store.alarms.find(x => x.id === +li.dataset.id);
  if (e.target.closest('.switch')) { switchOn(a, !a.on); sync(); } else edit(a);
});
$('pick').addEventListener('click', () => { try { $('pick').showPicker(); } catch {} });
$('pick').addEventListener('input', () => { const v = $('pick').value.slice(0, 5); if (valid(v)) { draft.time = v; form(); } });
$('days').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const d = +b.dataset.d; draft.days = draft.days.includes(d) ? draft.days.filter(x => x !== d) : [...draft.days, d].sort(); form();
});
$('cancel').addEventListener('click', () => $('edit').close());
$('saveAlarm').addEventListener('click', () => {
  if (!draft.id) draft.id = Math.max(0, ...store.alarms.map(a => a.id)) + 1;
  switchOn(draft, true);                              // saving switches it on, like the iPhone clock
  store.alarms = [...store.alarms.filter(a => a.id !== draft.id), draft];
  $('edit').close(); list(); sync();
});
$('remove').addEventListener('click', () => {
  if (!$('remove').className) { $('remove').className = 'sure'; put('remove', 'Tap again to delete'); return; }
  store.alarms = store.alarms.filter(a => a.id !== draft.id); $('edit').close(); list(); sync();
});

/* ---------- other controls ---------- */
$('list').innerHTML = SOUNDS.map(([id, name]) => `<button type="button" role="radio" data-s="${id}">${name}<svg viewBox="0 0 24 24" fill="none" stroke="#ff8d7a" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 13l5 5L20 6"/></svg></button>`).join('');
$('list').addEventListener('click', e => { const b = e.target.closest('button'); if (b) preview(b.dataset.s); });
$('start').addEventListener('click', sync);
$('stop').addEventListener('click', settle);
$('test').addEventListener('click', test);
for (const [b, d] of [['openSounds','sounds'],['openAuto','auto']]) $(b).addEventListener('click', () => $(d).showModal());
for (const d of document.querySelectorAll('dialog')) {
  d.addEventListener('click', e => { if (e.target === d && e.offsetY < 0 || e.target.className === 'done') d.close(); });
  d.addEventListener('close', () => { touched = Date.now(); if (mode === 'preview') settle(); });
}
/* Reopened with alarms on: any touch starts them. The switches do their own starting. */
document.addEventListener('click', e => {
  touched = Date.now(); if (!e.target.closest('#list,#stop')) unlock();
  if (anyOn() && (mode === 'off' || blocked) && !e.target.closest('.switch,#start,#list,#saveAlarm,#remove,#stop')) sync();
}, true);
document.addEventListener('pointerdown', () => { touched = Date.now(); }, true);

let clip = null;
$('openAuto').hidden = framed;
$('openAuto').addEventListener('click', async () => {
  clip = null;
  try { const r = await fetch(file(store.sound)); if (r.ok) clip = new File([await r.blob()], 'Shabbat Alarm.mp3', { type:'audio/mpeg' }); } catch {}
});
$('save').addEventListener('click', async () => {
  try { if (clip && navigator.canShare && navigator.canShare({ files:[clip] })) return await navigator.share({ files:[clip] }); }
  catch (e) { if (e.name === 'AbortError') return; }
  const a = document.createElement('a');
  a.href = clip ? URL.createObjectURL(clip) : file(store.sound); a.download = 'Shabbat Alarm.mp3'; a.click();
});

/* ---------- updates: load a new version by itself, but never while alarms run or a sheet is open ---------- */
function refresh() { if (update && mode === 'off' && !document.querySelector('dialog[open]')) location.reload(); }
let worker = null;
if (!framed && 'serviceWorker' in navigator) {
  const had = navigator.serviceWorker.controller;
  navigator.serviceWorker.addEventListener('controllerchange', () => { if (had) { update = true; refresh(); } });
  navigator.serviceWorker.register('sw.js', { updateViaCache:'none' }).then(r => worker = r).catch(() => {});
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) return;
  touched = Date.now(); worker && worker.update().catch(() => {});
  if (mode !== 'off') { awake(); if (mode === 'wait' && hush.paused) stay(); }
  tick(); refresh();
});

/* ---------- start ---------- */
next(); save(); list(); draw();
use(store.sound);
load('silent').then(() => { if (hush.paused && !spare) { calm(); if (mode === 'wait') stay(); } }).catch(() => {});
load(store.sound).then(u => { if (bell.paused && bell.dataset.s === store.sound) bell.src = u; }).catch(() => {})
  .then(() => Promise.allSettled(SOUNDS.map(s => load(s[0]))));
if (anyOn()) sync();                                  // start by itself where the phone allows it; otherwise the button shows
}
