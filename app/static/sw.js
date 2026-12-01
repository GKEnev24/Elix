// Elix service worker. Caches only the static shell and the offline page.
// Never caches /api/* or any signed-in HTML: those are fetched from the network
// every time; with no connection a page load shows /offline instead.

const CACHE = "elix-shell-v2";
const SHELL = ["/offline", "/static/css/tokens.css", "/static/css/base.css", "/static/css/pages.css", "/static/css/components.css", "/static/css/focus.css", "/static/css/motion.css", "/static/js/theme.js", "/static/img/icon.svg"];

self.addEventListener("install", (event) => {
  // fetched without cookies: the stored copies can never hold anything signed-in
  const requests = SHELL.map((path) => new Request(path, { credentials: "omit" }));
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(requests)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;

  // pages are left to the browser (so sign-in cookies work as usual);
  // only when the device is offline does the worker answer with /offline
  if (request.mode === "navigate") {
    if (self.navigator.onLine === false) event.respondWith(caches.match("/offline"));
    return;
  }

  // static files: the shell copy, and only when offline
  if (url.pathname.startsWith("/static/") && self.navigator.onLine === false) {
    event.respondWith(caches.match(request, { ignoreSearch: true }).then((hit) => hit || Response.error()));
  }
});
