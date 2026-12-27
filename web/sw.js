/* denge service worker: uygulama kabuğunu önbelleğe alır, API isteklerini asla önbelleğe almaz,
   telefon bildirimlerini gösterir. */
const VERSION = 'denge-v10';
const SHELL = [
  '/',
  '/index.html',
  '/css/app.css',
  '/js/app.js',
  '/js/api.js',
  '/js/install.js',
  '/js/push.js',
  '/js/ui.js',
  '/manifest.webmanifest',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/maskable-512.png',
  '/icons/apple-touch-icon.png',
  '/icons/favicon-32.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(VERSION).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // yazı tipleri vb. tarayıcıya bırakılır
  if (url.pathname.startsWith('/api/')) return;   // API her zaman ağdan

  if (req.mode === 'navigate') {
    // Sayfa gezintisi: önce ağ, bağlantı yoksa önbellekteki uygulama kabuğu
    event.respondWith(
      fetch(req).catch(() => caches.match('/index.html'))
    );
    return;
  }

  // Statik dosyalar: önce ağ (güncel sürüm), bağlantı yoksa önbellek
  event.respondWith(
    caches.open(VERSION).then(async (cache) => {
      try {
        const res = await fetch(req);
        if (res.ok) cache.put(req, res.clone());
        return res;
      } catch {
        const cached = await cache.match(req);
        return cached || Response.error();
      }
    })
  );
});

// ------------------------------------------------------------ telefon bildirimleri
self.addEventListener('push', (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { body: event.data ? event.data.text() : '' };
  }
  const title = data.title || 'denge';
  event.waitUntil(self.registration.showNotification(title, {
    body: data.body || '',
    icon: '/icons/icon-192.png',
    tag: data.tag || 'denge',
    renotify: Boolean(data.tag),
    lang: 'tr',
    data: { url: typeof data.url === 'string' && data.url.startsWith('/') ? data.url : '/' },
  }));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const target = new URL((event.notification.data && event.notification.data.url) || '/', self.location.origin).href;
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const client of windows) {
      if (new URL(client.url).origin !== self.location.origin) continue;
      await client.focus();
      if ('navigate' in client) {
        try { await client.navigate(target); } catch { /* bazı tarayıcılarda izin yok */ }
      }
      return;
    }
    await self.clients.openWindow(target);
  })());
});
