const CACHE="fakeloc-mobile-2.1.1";
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(['./','index.html','mobile.css','leaflet.css','leaflet.js','app.js','manifest.webmanifest','icon.png']))))
self.addEventListener('fetch',e=>{if(new URL(e.request.url).origin===self.location.origin)e.respondWith(caches.open(CACHE).then(c=>c.match(e.request)).then(hit=>hit||fetch(e.request)))})
