// Sends the Friday reminder to the phone. PHONE is the code from the app (a secret of this repository).
// node remind.js when  -> prints how many seconds to wait, or "no";   node remind.js send [test]
const AT = 15 * 60 + 40;                               // 3:40 PM, on the clock of the phone
const minutes = (zone, now) => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: zone, weekday: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).formatToParts(now).map(x => [x.type, x.value])); return { day: p.weekday, min: +p.hour * 60 + +p.minute + +p.second / 60 }; };
function when(zone, now) { const { day, min } = minutes(zone, now), left = AT - min; return day !== 'Fri' || left > 50 || left < -90 ? 'no' : String(Math.max(0, Math.round(left * 60))); }
async function send(code, test) {
  const push = require('web-push'), text = test ? { title: 'Reminder works ✓', body: 'It comes every Friday at 3:40 PM.' } : { title: 'Shabbat is coming', body: 'Tap here. Volume up. Wait for Ready ✓' };
  const o = { vapidDetails: { subject: 'https://leonj2.github.io/shabbat-alarm/', publicKey: code.open, privateKey: code.key }, TTL: 3 * 3600, urgency: 'high' };
  return push.sendNotification(code.sub, JSON.stringify(text), o);
}
module.exports = { when, send };
if (require.main === module) (async () => {
  if (!process.env.PHONE) { console.log('no'); return; }
  const code = JSON.parse(process.env.PHONE);
  if (process.argv[2] === 'when') return console.log(when(code.zone, new Date()));
  for (let i = 0; ; i++) try { const r = await send(code, process.argv[3] === 'test'); return console.log('sent', r.statusCode); }
  catch (e) { console.log('not sent', e.statusCode || e.code, String(e.body || '').slice(0, 200)); if (i > 3 || [400, 403, 404, 410].includes(e.statusCode)) process.exit(1); await new Promise(r => setTimeout(r, 2e4)); }     // 410: the phone has turned it off
})();
