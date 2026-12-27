// Service Worker - Ezan Vakitleri
/* global VERSION */
const CACHE_VERSION = '${VERSION}';
const STATIC_CACHE = `cv-static-v${CACHE_VERSION}`;
const API_CACHE    = `cv-api-v${CACHE_VERSION}`;
const GAME_CACHE   = `cv-game-v${CACHE_VERSION}`;
const JS_CACHE     = `cv-js-v${CACHE_VERSION}`;
const CSS_CACHE    = `cv-css-v${CACHE_VERSION}`;

// // console.log('[SW] Loading, CACHE_VERSION:', CACHE_VERSION);

// ── Statik dosyalar (İkonlar) ──────────────────────────────────────────────
const SPRITE_URL = `/static/icons/sprite.svg?v=${CACHE_VERSION}`;
const STATIC_ASSETS = [
    SPRITE_URL,
    "/static/ui/selcuk.svg",
    "/static/ui/horizon.svg?v=2",
    '/static/icons/cagri-vakti.svg',
    '/static/icons/android/mono-192.png?v=3',
    '/static/icons/android/mono-512.png?v=3',
    '/static/icons/android/maskable-512.png?v=3',
    `/static/fonts/Amiri-Regular.woff2?v=${CACHE_VERSION}`,
    '/static/icons/android/android-launchericon-96-96.png?v=2',
    '/static/icons/ios/180.png?v=3',
    '/static/icons/android/android-launchericon-192-192.png?v=3',
    '/static/icons/android/android-launchericon-512-512.png?v=3',
    '/static/icons/windows11/Square150x150Logo.scale-100.png?v=2',
];

// ── Sayfa URL'leri ───────────────────────────────────────────────────────────
const PAGE_ASSETS = [
    '/',
    '/offline',
    '/sehir',
    '/imsakiye',
    '/ramazan',
    '/neden-biz',
    '/indir',
    '/konum-bul',
    '/iletisim',
    '/ilkelerimiz',
    '/bilgi-kosesi',
    '/asal-sayi',
    '/Mustafa-Kemal-Ataturk',
];

// ── Cross-origin subdomain dosyaları (js. ve css.yigitgulyurt.net.tr) ────────
const JS_ASSETS = [
    `https://js.yigitgulyurt.net.tr/cagrivakti/inappredirect.cagrivakti.js?v=${CACHE_VERSION}`,
];

const CSS_ASSETS = [
    `https://css.yigitgulyurt.net.tr/cagrivakti/main.cagrivakti.css?v=${CACHE_VERSION}`,
];

// JS_ASSETS ve CSS_ASSETS'i Request objelerine çevir
const JS_REQUESTS = JS_ASSETS.map(
    (url) => new Request(url, { mode: 'cors', credentials: 'omit' })
);
const CSS_REQUESTS = CSS_ASSETS.map(
    (url) => new Request(url, { mode: 'cors', credentials: 'omit' })
);

// ── Hiç önbelleğe alınmayacak URL'ler ─────────────
const NO_CACHE_URLS = [
    '/api/sehir/suanki_zaman',
    '/api/daily_content',
    '/api/status',
    '/manifest.json',
    '/kaynak/under-the-red-sky/jsons/saveState.json',
    '/stream/viewers',
    '/stream/ping',
    '/paylas/vakit',
];

// Yükleme (Install)
self.addEventListener('install', (event) => {
    // console.log('[SW] Installing...');
    event.waitUntil(
        Promise.all([
            caches.open(STATIC_CACHE).then((cache) => {
                // console.log('[SW] Pre-caching static assets');
                const urls = [...STATIC_ASSETS, ...PAGE_ASSETS];
                return Promise.all(urls.map(url => cache.add(url).catch(err => {
                    console.warn('[SW] Cannot cache', url, err);
                })));
            }),
            caches.open(JS_CACHE).then((cache) => {
                // console.log('[SW] Pre-caching JS assets');
                return cache.addAll(JS_REQUESTS).catch(err => {
                    console.warn('[SW] Some JS assets failed to cache:', err);
                });
            }),
            caches.open(CSS_CACHE).then((cache) => {
                // console.log('[SW] Pre-caching CSS assets');
                return cache.addAll(CSS_REQUESTS).catch(err => {
                    console.warn('[SW] Some CSS assets failed to cache:', err);
                });
            })
        ]).then(() => {
            // console.log('[SW] Install completed, skipping waiting');
            return self.skipWaiting();
        })
    );
});

// Aktifleştirme (Activate) - Eski önbellekleri temizle
self.addEventListener('activate', (event) => {
    // console.log('[SW] Activating...');
    event.waitUntil(
        caches.keys().then((cacheNames) => {
            const allowedCaches = [STATIC_CACHE, API_CACHE, GAME_CACHE, JS_CACHE, CSS_CACHE];
            // console.log('[SW] Allowed caches:', allowedCaches);
            // console.log('[SW] Found caches:', cacheNames);
            
            return Promise.all(
                cacheNames.map((cacheName) => {
                    if (!allowedCaches.includes(cacheName)) {
                        // console.log('[SW] Removing old cache:', cacheName);
                        return caches.delete(cacheName);
                    }
                })
            );
        }).then(() => {
            // console.log('[SW] Activate completed, claiming clients');
            return self.clients.claim().then(async () => {
                // Retire subscriptions created by earlier PWA versions.
                if (self.registration.pushManager) {
                    const sub = await self.registration.pushManager.getSubscription().catch(() => null);
                    if (sub) await sub.unsubscribe().catch(() => {});
                }
            });
        })
    );
});

// Aynı şehir ve sürüm için eşzamanlı istekler tek ağ yanıtını paylaşır.
const assetRequests = new Map();
async function loadVersionedAsset(request) {
    const cache = await caches.open(STATIC_CACHE);
    const cached = await cache.match(request);
    if (cached) return cached;

    const key = request.url;
    if (!assetRequests.has(key)) {
        const pending = fetch(request).then(async response => {
            if (response.ok) {
                try {
                    await cache.put(request, response.clone());
                } catch (error) {
                    console.warn('[SW] Cache write failed', error);
                }
            }
            return response;
        }).finally(() => assetRequests.delete(key));
        assetRequests.set(key, pending);
    }
    return (await assetRequests.get(key)).clone();
}

// İstekleri Yakalama (Fetch)
self.addEventListener('fetch', (event) => {
    if (event.request.method !== 'GET') return;

    const url = new URL(event.request.url);
    if (url.pathname === '/api/time' || url.hostname === 'server.arcgisonline.com' || url.pathname === '/iftar-haritasi/vakitler') return;
    if (url.pathname.startsWith('/admin') || url.pathname.endsWith('/imsakiye/ramazan.pdf')) return;

    if (url.origin === self.location.origin) {
        if (url.pathname === '/api/ramazan-akisi') return;
        // Aynı simgenin her manifest okumasında yeniden doğrulanmasını önle.
        if (url.pathname.startsWith('/static/icons/') && url.pathname.endsWith('.png')) {
            event.respondWith(loadVersionedAsset(event.request));
            return;
        }
        if (url.pathname === '/static/ui/horizon.svg' ||
            (url.pathname === '/static/ui/site.css' && url.searchParams.get('v') === CACHE_VERSION)) {
            event.respondWith(loadVersionedAsset(event.request));
            return;
        }
        if (url.pathname === '/manifest.json') {
            event.respondWith((async () => {
                const cache = await caches.open(STATIC_CACHE);
                try {
                    const response = await fetch(event.request, {cache:'no-cache'});
                    if (response.ok) await cache.put(event.request, response.clone()).catch(() => {});
                    return response;
                } catch (error) {
                    const fallback = await cache.match(event.request) || await cache.match('/manifest.json');
                    if (fallback) return fallback;
                    throw error;
                }
            })());
            return;
        }
        const font = url.pathname.startsWith('/static/fonts/') && url.pathname.endsWith('.woff2');
        if ((font || url.pathname === '/static/icons/sprite.svg') &&
            url.searchParams.get('v') === CACHE_VERSION) {
            event.respondWith(loadVersionedAsset(event.request));
            return;
        }
        // Eski sürümün varlıklarını yeni sürümle karıştırma.
        if (font || url.pathname === '/static/icons/sprite.svg') return;
    }

    // Harici görseller ve canlı yayın
    if (
        (url.hostname === 'yigitgulyurt.net.tr' &&
        url.pathname.startsWith('/image')) ||
        url.pathname.startsWith('/canli-kaynak/') ||
        url.pathname === '/stream/status' ||
        url.pathname.startsWith('/paylas/')
    ) {
        return;
    }

    // Oyun worker dosyaları bypass
    if (
        url.pathname === '/workermain.js' ||
        url.pathname.startsWith('/scripts/jobworker') ||
        url.pathname.startsWith('/scripts/dispatchworker')
    ) {
        return;
    }

    // Hiç cache'lenmeyecek URL'ler
    if (NO_CACHE_URLS.some(p => url.pathname === p)) {
        event.respondWith(fetch(event.request));
        return;
    }

    // Oyun dosyaları
    if (url.pathname.startsWith('/kaynak/under-the-red-sky/')) {
        event.respondWith(
            caches.open(GAME_CACHE).then((cache) => {
                return cache.match(event.request).then((cachedResponse) => {
                    const fetchPromise = fetch(event.request).then((networkResponse) => {
                        if (networkResponse && networkResponse.status === 200) {
                            cache.put(event.request, networkResponse.clone());
                        }
                        return networkResponse;
                    }).catch((err) => {
                        if (cachedResponse) {
                            return;
                        }
                        throw err;
                    });
                    return cachedResponse || fetchPromise;
                });
            })
        );
        return;
    }

    // API istekleri - Network-First
    if ((url.hostname === 'cagrivakti.com.tr' || url.hostname === 'www.cagrivakti.com.tr') && (url.pathname.startsWith('/api/cagri_vakitleri'))) {
        event.respondWith(
            fetch(event.request)
                .then((response) => {
                    if (response.ok) {
                        const responseClone = response.clone();
                        caches.open(API_CACHE).then((cache) => {
                            cache.put(event.request, responseClone);
                        });
                    }
                    return response;
                })
                .catch(async () => {
                    const cachedResponse = await caches.match(event.request);
                    if (cachedResponse) return cachedResponse;
                    return new Response(JSON.stringify({
                        durum: "hata",
                        mesaj: "İnternet bağlantısı yok ve veri henüz önbelleğe alınmamış."
                    }), {
                        status: 503,
                        headers: { 'Content-Type': 'application/json' }
                    });
                })
        );
        return;
    }

    // js. ve css.yigitgulyurt.net.tr
    if (
        url.hostname === 'js.yigitgulyurt.net.tr' ||
        url.hostname === 'css.yigitgulyurt.net.tr'
    ) {
        const targetCacheName = url.hostname === 'js.yigitgulyurt.net.tr' ? JS_CACHE : CSS_CACHE;

        event.respondWith(
            caches.match(event.request).then((cachedResponse) => {
                const fetchPromise = fetch(event.request, { mode: 'cors', credentials: 'omit' })
                    .then((networkResponse) => {
                        if (networkResponse && networkResponse.status === 200) {
                            caches.open(targetCacheName).then((cache) => {
                                cache.put(event.request, networkResponse.clone());
                            });
                        }
                        return networkResponse;
                    })
                    .catch(() => {
                        if (cachedResponse) {
                            return cachedResponse;
                        }
                    });

                return cachedResponse || fetchPromise;
            })
        );
        return;
    }

    // HTML sayfaları - Network-First
    if (event.request.mode === 'navigate') {
        event.respondWith(
            fetch(event.request)
                .then((response) => {
                    if (response.ok && response.status === 200 &&
                        !response.url.includes('/offline') &&
                        !response.url.includes('/kaynak/') &&
                        !response.url.includes('/canli-kaynak/')) {
                        const responseClone = response.clone();
                        caches.open(STATIC_CACHE).then((cache) => {
                            cache.put(event.request, responseClone);
                        });
                    }
                    return response;
                })
                .catch(async () => {
                    const cachedResponse = await caches.match(event.request);
                    if (cachedResponse) return cachedResponse;

                    const url = new URL(event.request.url);
                    const cleanResponse = await caches.match(url.pathname, { ignoreSearch: true });
                    if (cleanResponse) return cleanResponse;

                    const locationPage = /^\/(sehir|ilce)\//.test(url.pathname);
                    if (locationPage && !url.pathname.endsWith('/imsakiye')) {
                        const sehirResponse = await caches.match('/sehir');
                        if (sehirResponse) return sehirResponse;
                    }

                    if (url.pathname.startsWith('/imsakiye/') || (locationPage && url.pathname.endsWith('/imsakiye'))) {
                        const imsakiyeResponse = await caches.match('/imsakiye');
                        if (imsakiyeResponse) return imsakiyeResponse;
                    }

                    return caches.match('/offline');
                })
        );
        return;
    }

    // Statik dosyalar - Stale-While-Revalidate
    event.respondWith(
        caches.match(event.request).then((cachedResponse) => {
            const fetchPromise = fetch(event.request)
                .then((networkResponse) => {
                    if (networkResponse && networkResponse.status === 200) {
                        const responseToCache = networkResponse.clone();
                        caches.open(STATIC_CACHE).then((cache) => {
                            cache.put(event.request, responseToCache);
                        });
                    }
                    return networkResponse;
                })
                .catch((err) => {
                    if (cachedResponse) {
                        return;
                    }
                    throw err;
                });

            return cachedResponse || fetchPromise;
        })
    );
});
