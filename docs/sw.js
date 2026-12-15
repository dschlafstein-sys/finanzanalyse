// Netz zuerst (immer frische Daten), bei fehlender Verbindung die letzte Version aus dem Speicher
const C = 'fa-v1';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(['./', 'index.html', 'style.css', 'app.js', 'manifest.webmanifest']))); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.location.origin)) return;
  e.respondWith(fetch(e.request).then(r => { const copy = r.clone(); caches.open(C).then(c => c.put(e.request.url.split('?')[0], copy)); return r; })
    .catch(() => caches.match(e.request.url.split('?')[0])));
});
