/* Weeks of normal life. node weeks.js <rules> <seeds> */
const { serve, REPO, launch, check, UA } = require('./lib'); const { phone } = require('./phone');
const RULES = { free:{ background:'free' }, polite:{ background:'polite' }, late:{ background:'polite', lateUnit:true }, pauses:{ background:'polite', ambientPauses:true }, freezes:{ background:'polite', softFreezes:true }, awake:{ background:'polite', softAwake:true }, awakefree:{ background:'free', softAwake:true }, awakelate:{ background:'polite', softAwake:true, lateUnit:true },
  behind:{ background:'free', noAmbientBehind:true }, calls:{ background:'polite', callAmbient:true }, likely:{ background:'polite', noAmbientBehind:true }, likelylate:{ background:'polite', noAmbientBehind:true, lateUnit:true }, warm:{ background:'warm' }, strict:{ background:'warm', noAmbientBehind:true }, strictawake:{ background:'warm', noAmbientBehind:true, softAwake:true }, stricttells:{ background:'warm', noAmbientBehind:true, tells:true }, never:{ background:'never', noAmbientBehind:true } };
async function life({ weeks, friday }) {
  const P = window.P, D = Date, H = 36e5, out = []; await P.run(500); if (!document.getElementById('pop').hidden) await P.tap('#popYes'); else await P.tap('#start'); await P.run(3000); out.push(document.getElementById('status').textContent + ' / ' + document.getElementById('note').textContent.split('\n')[0]);
  const at = (day, h) => { const d = new D(P.now()); d.setHours(0, 0, 0, 0); return +d + day * 24 * H + h * H; };
  for (let day = 0; day < weeks * 7; day++) { const mid = at(0, 0) , wd = new D(P.now()).getDay(); const T = h => mid + h * H;
    if (wd !== 6) {                                   // a normal day: the phone in the hand, music, calls; on Friday until 17:00
      const stop = wd === 5 ? 17 : 23.5; let h = Math.max(7.5, (P.now() - mid) / H);
      while (h < stop) { const x = P.rand(); await P.show(false); await P.lock(false);
        if (x < .3) { await P.music(true); await P.lock(P.rand() < .6); await P.life(P.between(5, 50) * 6e4); if (P.musicOn()) await P.music(false); else P.note('music had been stopped'); }
        else if (x < .4) { await P.call(true); await P.life(P.between(1, 9) * 6e4); await P.call(false); }
        else if (x < .5) { if (wd === 5 || wd === 6) P.eve = (P.eve || 0) + 1; if (P.musicOn()) P.note('opened with music on'); await P.show(true); await P.life(P.between(5, 60) * 1000); await P.show(false); }
        else await P.life(P.between(1, 20) * 6e4);
        await P.lock(true); await P.life(P.between(2, 70) * 6e4); h = (P.now() - mid) / H; }
      if (friday && wd === 5) { await P.lock(false); await P.show(true); await P.run(4000); out.push('Friday: ' + document.getElementById('status').textContent + ' / ' + document.getElementById('note').textContent.split('\n')[0] + (document.getElementById('start').hidden ? '' : ' [button]')); if (!document.getElementById('pop').hidden) await P.tap('#popYes'); if (!document.getElementById('start').hidden) await P.tap('#start'); await P.run(3000); }
      if (wd !== 5 && P.rand() < .3) { await P.music(true); await P.lock(true); await P.life(P.between(10, 90) * 6e4); if (P.musicOn()) await P.music(false); }   // music to fall asleep
    }
    await P.lock(true); await P.until(T(24 + (wd === 6 ? 7.5 : 7.4))); }
  return { out, eve:P.eve || 0, buzz:P.buzz, heard:P.heard, stole:P.stole, held:P.held, slept:P.slept, errs:P.errs, st:P.state(), log:P.log };
}
module.exports = { RULES, life };
if (require.main === module) (async () => {
  const [names, seeds, weeks] = [(process.argv[2] || 'free').split(','), +(process.argv[3] || 1), +(process.argv[4] || 3)]; const st = await serve(REPO), b = await launch();
  await Promise.all(names.flatMap(n => Array.from({ length:seeds }, async (_, i) => { const seed = 11 + i * 97; const c = await b.newContext({ userAgent:UA('18_7'), timezoneId:'America/New_York', locale:'en-US', serviceWorkers:'block' }), p = await c.newPage(); p.setDefaultTimeout(0);
    await p.addInitScript(phone, { start:'2026-12-27T19:00:00-05:00', rules:RULES[n], seed, store:{ alarms:[{ id:1, time:'08:00', days:[6], on:true, sound:'sunrise', len:30 }], mine:[], plan:{ time:'08:00', days:[6], min:5 } } }); await p.addInitScript(() => { P.len = 30; }); p.on('pageerror', e => console.log('PAGE', e.message));
    await p.goto(st.url); const r = await p.evaluate(life, { weeks, friday:n === 'freezes' }); const f = t => new Date(t).toLocaleString('en-US', { timeZone:'America/New_York', weekday:'short', month:'short', day:'numeric', hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23' });
    const good = r.heard.length === weeks && r.heard.every(([a, z]) => / 08:00:0[0-1]$/.test(f(a + 600)) && Math.abs(z - a - 3e4) < 1500);
    check(`${n} ${seed}: rang every Shabbat at 8:00 for 30 s`, good, r.heard.map(([a, z]) => f(a) + ' +' + ((z - a) / 1000).toFixed(1)).join(' | ')); check(`${n} ${seed}: music never stopped`, !r.stole.length, r.stole.map(f).join()); check(`${n} ${seed}: no buzz`, !r.buzz.length, r.buzz.map(x => f(x[0]) + ' ' + x[1]).join()); check(`${n} ${seed}: kept awake a week`, r.held < (n === "freezes" || /^Ready/.test(r.out[0]) && false ? 30 * weeks : r.eve * 26 + (weeks - r.eve > 0 ? weeks - r.eve : 0) * 4.6) * 36e5, (r.held / weeks / 36e5).toFixed(1) + ' h; opened on ' + r.eve + ' Fridays; ' + r.out.join(' ; ')); check(`${n} ${seed}: no errors`, !r.errs.length, [...new Set(r.errs)].join()); if (!good || process.env.LOG) { require('fs').writeFileSync(`${__dirname}/log-${n}-${seed}.txt`, r.log.join('\n') + '\n' + JSON.stringify(r.st, null, 1)); } check(`${n} ${seed}: knows if waiting soft works`, r.st.store.sure === (n !== 'freezes') && r.st.store.way === (n === 'freezes' ? 1 : 0), r.st.store.sure + ' ' + r.st.store.way); await c.close(); })));
  const { end } = require('./lib'); await end(b, st); })().catch(e => { console.log('CRASH', e); process.exit(1); });
