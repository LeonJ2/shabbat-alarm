// Makes the app open without internet. Online, the page always comes from the network, so a new version shows on the next opening.
// When this file changes, set the number in V to the version of the page. Raise M only when a sound or an icon changes.
const V = 'shabbat-alarm-app-20', M = 'shabbat-alarm-media-5';
const ICONS = ['icons/icon-180.png', 'icons/icon-192.png', 'icons/icon-512.png'];
const fresh = u => new Request(u, { cache: 'no-store' });
self.addEventListener('install', e => e.waitUntil((async () => {
  await (await caches.open(V)).addAll(['./', 'manifest.webmanifest'].map(fresh));
  if ((await caches.keys()).includes('shabbat-alarm-1')) await self.skipWaiting();   // the first release never asks
})()));
// Take over only when a page of this version (or a newer one) is open and asks. Taking over while an old page reloads can hang the reload.
self.addEventListener('message', e => { if (+V.split('-').pop() <= e.data) self.skipWaiting(); });
self.addEventListener('activate', e => e.waitUntil((async () => {
  const keys = await caches.keys(), first = keys.includes('shabbat-alarm-1');
  await Promise.all(keys.filter(k => k.startsWith('shabbat-alarm-') && k !== V && k !== M).map(k => caches.delete(k)));
  await self.clients.claim();
  // The first release could not reload itself, so do it for it, once.
  if (first) for (const c of await self.clients.matchAll({ type: 'window' })) c.navigate(c.url).catch(() => {});
})()));
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || r.headers.has('range') || u.origin !== location.origin || u.searchParams.has('check')) return;
  const name = u.pathname.slice(new URL(self.registration.scope).pathname.length);
  if (ICONS.includes(name) || name.startsWith('tones/')) return e.respondWith((async () => {   // kept once used
    const c = await caches.open(M), hit = await c.match(name); if (hit) return hit;
    const x = await fetch(r); if (x.status === 200) e.waitUntil(c.put(name, x.clone())); return x;
  })());
  const page = r.mode === 'navigate';
  if (!page && name !== 'manifest.webmanifest') return;
  const key = page ? './' : name;
  e.respondWith((async () => {
    const c = await caches.open(V), net = fetch(fresh(new URL(key, self.registration.scope) + '?t=' + Date.now())).then(x => { if (!x.ok) throw 0; return x; });
    net.then(x => c.put(key, x.clone())).catch(() => {});
    const slow = new Promise((_, no) => setTimeout(no, 3000));
    try { return (await Promise.race([net, slow])).clone(); } catch { return await c.match(key) || net; }
  })());
});

// The Friday reminder. iPhone stops sending when a push shows nothing, so it always shows something.
self.addEventListener('push', e => e.waitUntil((async () => {
  let d = {}; try { d = e.data.json(); } catch {}
  await self.registration.showNotification(d.title || 'Shabbat Alarm', { body: d.body || 'Open the app. Volume up. Wait for Ready ✓', icon: 'icons/icon-192.png', tag: d.wake ? 'wake' : 'friday' });
  if (d.wake) { for (const c of await self.clients.matchAll({ type: 'window', includeUncontrolled: true })) c.postMessage({ signal: true }); await new Promise(r => setTimeout(r, 8000)); return; }   // the alarm is near: a page that waits in the background takes the sound now
  try { await (await caches.open('alarm-notes')).put('pushed', new Response(String(Date.now()))); } catch {}
})()));
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil((async () => { const l = await self.clients.matchAll({ type: 'window', includeUncontrolled: true }); return l.length ? l[0].focus() : self.clients.openWindow('./'); })());
});
