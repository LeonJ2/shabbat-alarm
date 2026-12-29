// Wakes the phone shortly before each alarm. WAKE: the times, written by the app into a variable of this repository, scrambled with the key in PHONE (the code of the reminder, a secret).
// The logs are public, so nothing here prints a time.
// node wake.js when -> "no", or a name for the next alarm;   run <name> waits and sends;   check -> can the times be read?   test sends one now
const crypto = require('crypto'), BEFORE = [20, 6], AHEAD = 120;      // minutes: the two messages;  how early a job may start to wait
const DAYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
function read(box, key) {
  const b = Buffer.from(box, 'base64url'), d = crypto.createDecipheriv('aes-256-gcm', crypto.createHash('sha256').update('alarm-times:' + key).digest(), b.subarray(0, 12));
  d.setAuthTag(b.subarray(-16)); return JSON.parse(Buffer.concat([d.update(b.subarray(12, -16)), d.final()]).toString());
}
const clock = (zone, now) => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: zone, weekday: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).formatToParts(now).map(x => [x.type, x.value])); return { day: DAYS.indexOf(p.weekday.toLowerCase()), min: +p.hour * 60 + +p.minute + +p.second / 60 }; };
function next(t, now) {                               // the next alarm: when (ms), or nothing in the next hours
  const { day, min } = clock(t.zone, now), l = (t.once || []).map(ms => (ms - now) / 6e4);
  DAYS.forEach((d, i) => { for (const x of (t.weekly || {})[d] || []) if (/^([01]\d|2[0-3]):[0-5]\d$/.test(x)) l.push((i - day + 7) % 7 * 1440 + +x.slice(0, 2) * 60 + +x.slice(3) - min); });
  const m = l.filter(x => x > 1 && x <= AHEAD).sort((a, b) => a - b)[0]; return m === undefined ? 0 : Math.round((+now + m * 6e4) / 6e4) * 6e4;
}
const name = (due, key) => crypto.createHmac('sha256', key).update(String(due)).digest('hex').slice(0, 16);
const plan = left => { const p = BEFORE.filter(b => b < left); return p.length ? p : [left]; };   // a late job still sends one at once
const said = (due, zone) => new Intl.DateTimeFormat('en-US', { timeZone: zone, hour: 'numeric', minute: '2-digit' }).format(due).replace(/\s/g, ' ');
async function send(code, body) {
  const push = require('web-push'), o = { vapidDetails: { subject: 'https://leonj2.github.io/shabbat-alarm/', publicKey: code.open, privateKey: code.key }, TTL: 900, urgency: 'high' };
  for (let i = 0; ; i++) try { const r = await push.sendNotification(code.sub, JSON.stringify({ title: 'Shabbat Alarm', body, wake: true }), o); console.log('sent', r.statusCode); return true; }
  catch (e) { console.log('not sent', e.statusCode || e.code); if (i > 3 || [400, 403, 404, 410].includes(e.statusCode)) return false; await new Promise(r => setTimeout(r, 1e4)); }
}
module.exports = { read, next, name, plan, said };
if (require.main === module) (async () => {
  const [what, id] = process.argv.slice(2), { PHONE, WAKE } = process.env; if (!PHONE) return console.log('no');
  const code = JSON.parse(PHONE); if (what === 'test') process.exit(await send(code, 'Wake-up test') ? 0 : 1);
  if (!WAKE) return console.log(what === 'check' ? 'The app has not sent the times yet' : 'no');
  let t; try { t = read(WAKE, code.key); } catch { if (what === 'check') { console.log('The times cannot be read: PHONE is not the code of this phone'); process.exit(1); } console.error('cannot read the times'); return console.log('no'); }
  if (what === 'check') {                                // how the setup stands. No times: everybody can read this
    console.log('The times can be read'); const [v, way, test, last] = t.how || []; if (v) console.log(['App version ' + +v, 'Ring when closed: ' + way, 'Test ring: ' + test, 'Last alarm: ' + last].map(x => String(x).slice(0, 60)).join('\n')); return; }
  const due = next(t, new Date()); if (what === 'when') return console.log(due ? name(due, code.key) : 'no');
  if (!due || name(due, code.key) !== id) process.exit(1);
  let ok = false; for (const b of plan((due - Date.now()) / 6e4)) { await new Promise(r => setTimeout(r, Math.max(0, due - b * 6e4 - Date.now()))); ok = await send(code, 'Alarm at ' + said(due, t.zone)) || ok; }
  process.exit(ok ? 0 : 1);
})();
