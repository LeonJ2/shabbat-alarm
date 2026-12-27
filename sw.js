// Pages come from the network when online, so a new upload reaches every phone by itself; offline uses the saved copy.
// Raise V with every upload (an open app notices it). Raise M only when sounds or icons change.
const V = 'shabbat-alarm-app-4', M = 'shabbat-alarm-media-1';
const APP = ['./', 'app.css', 'app.js', 'manifest.webmanifest'];
const MEDIA = ['icons/icon-180.png', 'icons/icon-192.png', 'icons/icon-512.png', ...['sunrise', 'chimes', 'harp', 'bright', 'classic'].map(s => `sounds/${s}.mp3`)];
const fresh = u => new Request(u, { cache: 'no-cache' });
self.addEventListener('install', e => e.waitUntil((async () => {
  await (await caches.open(V)).addAll(APP.map(fresh));
  await self.skipWaiting();
})()));
self.addEventListener('activate', e => e.waitUntil((async () => {
  const keys = await caches.keys(), first = keys.includes('shabbat-alarm-1');
  if (first) {                                        // keep the sounds already on the phone
    const old = await caches.open('shabbat-alarm-1'), m = await caches.open(M);
    for (const f of MEDIA) { const x = await old.match(f); if (x) await m.put(f, x); }
  }
  await Promise.all(keys.filter(k => k.startsWith('shabbat-alarm-') && k !== V && k !== M).map(k => caches.delete(k)));
  await self.clients.claim();
  // The first release could not reload itself, so do it for it, once.
  if (first) for (const c of await self.clients.matchAll({ type: 'window' })) c.navigate(c.url).catch(() => {});
})()));
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || r.headers.has('range') || u.origin !== location.origin) return;
  const name = u.pathname.slice(new URL(self.registration.scope).pathname.length);
  if (MEDIA.includes(name)) return e.respondWith((async () => {   // saved the first time it is used; the app loads every sound at start
    const c = await caches.open(M), hit = await c.match(name); if (hit) return hit;
    const x = await fetch(r); if (x.status === 200) e.waitUntil(c.put(name, x.clone())); return x;
  })());
  const key = r.mode === 'navigate' ? './' : name;
  if (!APP.includes(key)) return;
  e.respondWith((async () => {
    const c = await caches.open(V), net = fetch(fresh(u.origin + u.pathname)).then(x => { if (!x.ok) throw 0; return x; });
    net.then(x => c.put(key, x.clone())).catch(() => {});
    const slow = new Promise((_, no) => setTimeout(no, 3000));
    try { return (await Promise.race([net, slow])).clone(); } catch { return await c.match(key) || net; }
  })());
});
