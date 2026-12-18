/* 자재SOS 서비스 워커
 * - 앱 껍데기(index.html·아이콘·manifest)는 캐시해 두고, 지도와 검색 결과는 항상 네트워크 우선
 * - 오프라인이면 마지막으로 열었던 화면을 보여준다
 */
const CACHE_NAME = 'jajaesos-v5'; // v5: 헤더에 👀 오늘 방문자 수 추가
const APP_SHELL = [
  './index.html',
  './manifest.json',
  './icon-192.png',
  './icon-512.png',
  './icon-maskable-192.png',
  './icon-maskable-512.png',
  './apple-touch-icon.png',
  './favicon-32.png',
  './favicon-16.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  // 페이지 이동: 네트워크 우선(새 버전 즉시 반영), 실패 시 캐시된 껍데기
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request, { cache: 'no-cache' })
        .then((response) => {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put('./index.html', copy));
          return response;
        })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }

  // 그 외(아이콘·지도 타일·카카오 SDK 등): 네트워크 우선, 캐시가 있으면 대신 응답
  event.respondWith(fetch(request).catch(() => caches.match(request)));
});
