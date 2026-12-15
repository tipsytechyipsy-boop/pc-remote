// PC Remote service worker
// - caches the app so it opens (and shows "Wake PC") even when the PC is off
// - receives files shared from other Android apps ("Share > PC Remote")
const CACHE = 'pcremote-v5';
const SHARE = 'pcremote-share';
const SHELL = ['./', 'index.html', 'manifest.json', 'apple-touch-icon.png', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png', 'jsqr.js'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== SHARE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);

  // Android share sheet -> stash the files, then open the app to upload them
  if (e.request.method === 'POST' && url.pathname.endsWith('/share')) {
    e.respondWith((async () => {
      const fd = await e.request.formData();
      const c = await caches.open(SHARE);
      await Promise.all((await c.keys()).map(k => c.delete(k)));
      let i = 0;
      for (const f of fd.getAll('files')) {
        if (!f || typeof f === 'string') continue;
        await c.put(`./__shared/${i++}`, new Response(f, { headers: {
          'x-name': encodeURIComponent(f.name || `shared-${i}`), 'content-type': f.type || 'application/octet-stream' } }));
      }
      const text = [fd.get('title'), fd.get('text'), fd.get('url')].filter(Boolean).join('\n');
      if (!i && text) await c.put('./__shared/text', new Response(text));
      return Response.redirect('./?shared=1', 303);
    })());
    return;
  }

  if (e.request.method !== 'GET' || url.pathname.includes('/api/')) return; // never cache live data
  e.respondWith(
    fetch(e.request).then(r => {
      const copy = r.clone();
      caches.open(CACHE).then(c => c.put(e.request, copy));
      return r;
    }).catch(() => caches.match(e.request, { ignoreSearch: true }).then(r => r || caches.match('index.html')))
  );
});
