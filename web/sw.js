/* FotoTakip service worker: uygulama kabuğunu ve son verileri önbellekte tutar.
   Yalnızca güvenli bağlamda (https veya localhost) çalışır. */
importScripts('/i18n.js');

const VERSION = 'ft-2.2.0';
const TILES = 'ft-tiles';
const TILE_LIMIT = 800; // yaklaşık 15-20 MB
const DICTIONARIES = Object.keys(I18N.languages).filter(code => code !== 'tr').map(code => `/i18n/${code}.json`);
const SHELL = ['/', '/app.js', '/i18n.js', ...DICTIONARIES, '/vendor/qrcode.js', '/styles.css', '/manifest.webmanifest', '/icon.svg', '/palettes.json', '/vendor/leaflet/leaflet.js', '/vendor/leaflet/leaflet.css'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION && /^ft-\d+\.\d+\.\d+$/.test(k)).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

const networkFirst = async req => {
  const cache = await caches.open(VERSION);
  try {
    const res = await fetch(req);
    if (res.status === 401 || res.status === 403) await cache.delete(req);
    if (res.ok) await cache.put(req, res.clone()).catch(() => {});
    return res;
  } catch (err) {
    const hit = await cache.match(req, { ignoreSearch: req.mode === 'navigate' });
    if (hit) return hit;
    if (req.mode === 'navigate') return cache.match('/');
    throw err;
  }
};

self.addEventListener('message', e => {
  if (e.data === 'clear-private') e.waitUntil(caches.open(VERSION).then(cache => cache.delete('/api/bootstrap')));
});

/* Harita karoları: bakılan bölgeler önbellekte kalır, internet yokken de görünür.
   OpenStreetMap kurallarına uygun olarak toplu indirme yapılmaz; yalnızca görüntülenen karolar saklanır. */
const tile = async req => {
  const cache = await caches.open(TILES);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === 'opaque') {
    await cache.put(req, res.clone());
    const keys = await cache.keys();
    for (let i = 0; i < keys.length - TILE_LIMIT; i++) await cache.delete(keys[i]);
  }
  return res;
};

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.hostname === 'tile.openstreetmap.org') { e.respondWith(tile(req)); return; }
  if (url.origin !== location.origin) return;
  if (url.pathname === '/takip.html' || url.pathname === '/takip.js' || url.pathname.startsWith('/api/takip')) return;
  if (url.pathname === '/dogrula.html' || url.pathname === '/dogrula.js') return;
  if (['/teklif.html', '/teklif.js'].includes(url.pathname) || url.pathname.startsWith('/api/teklif')) return;
  if (url.pathname === '/api/events' || url.pathname === '/api/backup') return;
  if (url.pathname.startsWith('/files/')) { e.respondWith(fetch(req, { cache: 'no-store' })); return; }
  if (url.pathname === '/api/bootstrap' && url.searchParams.has('fresh')) {
    e.respondWith((async () => {
      const res = await fetch(req, { cache: 'no-store' });
      const cache = await caches.open(VERSION);
      if (res.ok) await cache.put('/api/bootstrap', res.clone()).catch(() => {});
      else await cache.delete('/api/bootstrap');
      return res;
    })());
    return;
  }
  if (url.pathname === '/api/bootstrap' || req.mode === 'navigate' || SHELL.includes(url.pathname)) { e.respondWith(networkFirst(req)); return; }
});
