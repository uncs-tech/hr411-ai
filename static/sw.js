// hr411.ai Service Worker — PWA support
const CACHE_NAME = 'hr411-v1';

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', () => self.clients.claim());

self.addEventListener('fetch', (event) => {
    // Network-first for API calls, cache-first for static assets
    if (event.request.url.includes('/api/')) {
        event.respondWith(fetch(event.request));
    }
});
