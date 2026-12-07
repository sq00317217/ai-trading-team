const CACHE_NAME = "investment-desk-v5";
const SHELL_FILES = [
  "/",
  "/index.html",
  "/app.js",
  "/dom.js",
  "/templates.js",
  "/offline-engine.js",
  "/styles.css",
  "/manifest.webmanifest",
  "/icon.png",
  "/py/manifest.json",
  "/vendor/pyodide/pyodide.mjs",
  "/vendor/pyodide/pyodide.asm.mjs",
  "/vendor/pyodide/pyodide.asm.wasm",
  "/vendor/pyodide/python_stdlib.zip",
  "/vendor/pyodide/pyodide-lock.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(CACHE_NAME);
      const manifest = await (await fetch("/py/manifest.json", { cache: "no-cache" })).json();
      const pythonFiles = manifest.files.map((file) => `/py/${file}`);
      await cache.addAll([...SHELL_FILES, ...pythonFiles]);
      await self.skipWaiting();
    })(),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const names = await caches.keys();
      await Promise.all(names.filter((name) => name !== CACHE_NAME).map((name) => caches.delete(name)));
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  const isSameOrigin = url.origin === self.location.origin;
  if (event.request.method !== "GET" || !isSameOrigin || url.pathname.startsWith("/api/")) return;

  event.respondWith(
    (async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(event.request);
      const refresh = fetch(event.request)
        .then((response) => {
          if (response.ok) cache.put(event.request, response.clone());
          return response;
        })
        .catch(() => undefined);
      return cached ?? (await refresh) ?? Response.error();
    })(),
  );
});
