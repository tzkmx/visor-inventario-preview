/* Service worker: red primero (así las actualizaciones llegan solas) y copia local si no hay internet.
   Para forzar una actualización de la copia local, cambia el número de VERSION. */
const VERSION = 'visorinv-v14';
const ARCHIVOS = ['./', 'index.html', 'datos-ejemplo.csv', 'xlsx.full.min.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(ARCHIVOS)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => /^visorinv-v\d+$/.test(k) && k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  e.respondWith(
    fetch(req).then(res => {
      if (res.ok) { const copia = res.clone(); caches.open(VERSION).then(c => c.put(req, copia)); }
      return res;
    }).catch(() => {
      const path = new URL(req.url).pathname;
      const dataOrPlugin = path.endsWith('.csv') || path.endsWith('.js') && path.includes('/inventario-plugins/');
      return caches.match(req, { ignoreSearch: true }).then(m => m || (dataOrPlugin ? new Response('No disponible sin conexión', {status: 503, headers: {'Content-Type':'text/plain; charset=utf-8'}}) : caches.match('index.html')));
    })
  );
});
