// Service worker minimo: sin cache, solo hace falta para poder instalar la app.
self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", function (e) {
  var req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  e.respondWith(fetch(req).catch(function () {
    return new Response(
      "<!DOCTYPE html><meta charset=utf-8><meta name=viewport content='width=device-width'>" +
      "<body style='background:#101216;color:#eee;font:5vmin sans-serif;text-align:center;padding:10vmin'>" +
      "El PC no responde. Abre INICIAR.bat y conecta el cable.</body>",
      { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } });
  }));
});
