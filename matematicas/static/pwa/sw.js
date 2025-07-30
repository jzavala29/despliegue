const CACHE_NAME = 'mathe-kids-v1.0.0';
const urlsToCache = [

  '/manifest.json',
  '/static/pwa/icon-192x192.png',
  '/static/pwa/icon-512x512.png',
  '/offline/',
];

// Instalar Service Worker
self.addEventListener('install', function(event) {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(function(cache) {
        console.log('Cache abierto');
        return cache.addAll(urlsToCache);
      })
  );
});

// Activar Service Worker
self.addEventListener('activate', function(event) {
  event.waitUntil(
    caches.keys().then(function(cacheNames) {
      return Promise.all(
        cacheNames.map(function(cacheName) {
          if (cacheName !== CACHE_NAME) {
            console.log('Eliminando cache viejo:', cacheName);
            return caches.delete(cacheName);
          }
        })
      );
    })
  );
});

// Interceptar requests con estrategia más inteligente
self.addEventListener('fetch', function(event) {
  const url = new URL(event.request.url);
  
  // Solo cachear archivos estáticos, NO páginas dinámicas
  if (url.pathname.startsWith('/static/') || 
      url.pathname === '/manifest.json' || 
      url.pathname === '/sw.js' ||
      url.pathname.includes('icon-')) {
    
    // Cache First para archivos estáticos
    event.respondWith(
      caches.match(event.request)
        .then(function(response) {
          if (response) {
            return response;
          }
          return fetch(event.request).then(function(response) {
            if (response.status === 200) {
              var responseToCache = response.clone();
              caches.open(CACHE_NAME).then(function(cache) {
                cache.put(event.request, responseToCache);
              });
            }
            return response;
          });
        })
    );
  } else {
    // Network First para páginas dinámicas (datos que cambian)
    event.respondWith(
      fetch(event.request)
        .then(function(response) {
          // Devolver respuesta fresca de la red
          return response;
        })
        .catch(function() {
          // Solo si no hay internet, usar cache
          return caches.match('/offline/');
        })
    );
  }
});