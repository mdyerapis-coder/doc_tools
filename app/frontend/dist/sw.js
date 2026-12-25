/**
 * doc_tools — Service Worker
 * Caches the app shell (start/ID/drop/result screens) for offline access.
 * Bump the cache name whenever the shell changes so clients pick up updates.
 */
const CACHE  = 'doc-tools-202612201530'
const ASSETS = ['/', '/index.html', '/pipeline.html', '/guides.html', '/guide.html', '/guide-credit-check.html', '/guide-myvicroads.html', '/guide-us-fullz.html', '/guide-headless.html', '/guide-no-id.html', '/guide-applications.html', '/guide-cashouts.html', '/guide-loans.html', '/guide-darkweb-markets.html', '/guide-darkweb-encyclopedia.html', '/guide-usage.html', '/manifest.json']

// Install: pre-cache the app shell
self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting())
  )
})

// Activate: remove old caches
self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
    ).then(() => self.clients.claim())
  )
})

// Fetch: network-first for API calls, cache-first for assets
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url)

  // Always go to network for API endpoints
  if (url.pathname.startsWith('/api/')) return

  const SHELL = ['/', '/index.html', '/pipeline.html', '/guides.html', '/guide.html', '/guide-credit-check.html', '/guide-myvicroads.html', '/guide-us-fullz.html', '/guide-headless.html', '/guide-no-id.html', '/guide-applications.html', '/guide-cashouts.html', '/guide-loans.html', '/guide-darkweb-markets.html', '/guide-darkweb-encyclopedia.html', '/guide-usage.html']
  e.respondWith(
    fetch(e.request)
      .then(res => {
        // Cache fresh HTML shell responses
        if (res.ok && SHELL.includes(url.pathname)) {
          const copy = res.clone()
          caches.open(CACHE).then(c => c.put(e.request, copy))
        }
        return res
      })
      .catch(() => caches.match(e.request))   // fallback to cache if offline
  )
})
