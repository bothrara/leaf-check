// Keeps the page itself on the phone, so that it opens without a network.
const FILES = ["./", "app.js", "manifest.json"];
self.addEventListener("install", e => e.waitUntil(caches.open("v1").then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method === "GET") e.respondWith(fetch(e.request).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
