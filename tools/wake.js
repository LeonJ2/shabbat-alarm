// Wakes the phone shortly before each alarm. The times are in wake.json, for example { "sat": ["08:00"] }, on the clock of the phone; PHONE is the code from the app.
// node wake.js when -> "no", or the day and the time of the next alarm;   node wake.js run <time> waits and sends;   node wake.js test sends one now
const BEFORE = [20, 6], AHEAD = 180;                  // minutes: the two signals;  how early a job may start to wait
const clock = (zone, now) => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: zone, weekday: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).formatToParts(now).map(x => [x.type, x.value])); return { day: p.weekday, min: +p.hour * 60 + +p.minute + +p.second / 60 }; };
const DAYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
function left(id, zone, now) { const [d, t] = id.split('_'), { day, min } = clock(zone, now), ahead = (DAYS.indexOf(d) - DAYS.indexOf(day.toLowerCase()) + 7) % 7; return ahead * 1440 + +t.slice(0, 2) * 60 + +t.slice(3) - min; }   // sat_08:00 -> minutes until the alarm
function next(times, zone, now) { return DAYS.flatMap(d => (times[d] || []).filter(t => /^([01]\d|2[0-3]):[0-5]\d$/.test(t)).map(t => d + '_' + t)).map(id => [id, left(id, zone, now)]).filter(x => x[1] > 1 && x[1] <= AHEAD).sort((a, b) => a[1] - b[1]).map(x => x[0]); }
const plan = l => { const p = BEFORE.filter(b => b < l); return p.length ? p : [l]; };   // a late job still sends one at once
const said = id => { const t = id.split('_')[1]; const h = +t.slice(0, 2); return (h % 12 || 12) + t.slice(2) + (h < 12 ? ' AM' : ' PM'); };
async function send(code, body) {
  const push = require('web-push'), o = { vapidDetails: { subject: 'https://leonj2.github.io/shabbat-alarm/', publicKey: code.open, privateKey: code.key }, TTL: 900, urgency: 'high' };
  for (let i = 0; ; i++) try { const r = await push.sendNotification(code.sub, JSON.stringify({ title: 'Shabbat Alarm', body, wake: true }), o); console.log('sent', r.statusCode); return true; }
  catch (e) { console.log('not sent', e.statusCode || e.code); if (i > 3 || [400, 403, 404, 410].includes(e.statusCode)) return false; await new Promise(r => setTimeout(r, 1e4)); }
}
module.exports = { left, next, plan, said, clock };
if (require.main === module) (async () => {
  const [what, time] = process.argv.slice(2); if (!process.env.PHONE) return console.log('no');
  const code = JSON.parse(process.env.PHONE), times = JSON.parse(require('fs').readFileSync(__dirname + '/../wake.json', 'utf8'));
  if (what === 'when') return console.log(next(times, code.zone, new Date())[0] || 'no');
  if (what === 'test') process.exit(await send(code, 'Wake-up test') ? 0 : 1);
  let ok = false; for (const b of plan(left(time, code.zone, new Date()))) { const l = left(time, code.zone, new Date()); await new Promise(r => setTimeout(r, Math.max(0, (l - b) * 6e4))); ok = await send(code, 'Alarm at ' + said(time)) || ok; }
  process.exit(ok ? 0 : 1);
})();
