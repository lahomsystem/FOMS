/** 화면 빠르기를 재어 서버에 보낸다. */

type Payload = Record<string, unknown>;
type Timed = Payload & { value: number };
type Page = Window & { __FOMS_RUM_SWAP_BOUND?: boolean };

const page = window as unknown as Page;

const ENDPOINT = '/api/foms/rum';

/** 화면을 닫는 중에도 나가도록 sendBeacon 을 먼저 쓴다. */
function sendMetric(body: Payload): void {
  const json = JSON.stringify(body);
  if (navigator.sendBeacon) {
    navigator.sendBeacon(ENDPOINT, new Blob([json], { type: 'application/json' }));
    return;
  }
  fetch(ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: json,
    keepalive: true,
  }).catch(function () { /* 못 보내도 화면 일에는 지장이 없다 */ });
}

function basePayload() {
  return {
    path: window.location.pathname,
    viewport: window.innerWidth + 'x' + window.innerHeight,
    mobile_v2: document.body && document.body.classList.contains('erp-mobile-v2-layout'),
  };
}

// INP 는 화면 하나에서 가장 느린 반응 1건이다. 항목마다 보내면 글자 하나에도 여러 건이 나가
// 서버 요청 한도에 걸리므로, 가장 큰 값만 들고 있다가 화면을 떠나거나 탭을 바꿀 때 한 번 보낸다.
let worstInp: Timed | null = null;
// 기기 한 대가 하루에 보내는 INP 는 INP_DAILY_CAP 건까지다. 느린 기기 한 대가 하루 통계를 끌어올리지 않게 막는다.
// 저장소를 못 쓰면(사생활 보호 모드 등) 그냥 보낸다.
const INP_DAILY_CAP = 20;
const INP_DAILY_KEY = 'foms_rum_inp_daily';

function takeInpDailySlot(): boolean {
  try {
    const d = new Date();
    const today = d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate();
    const saved = JSON.parse(window.localStorage.getItem(INP_DAILY_KEY) || 'null');
    const count = saved && saved.date === today ? saved.count : 0;
    if (count >= INP_DAILY_CAP) { return false; }
    window.localStorage.setItem(INP_DAILY_KEY, JSON.stringify({ date: today, count: count + 1 }));
  } catch (e) { /* 저장소를 못 쓰면 보낸다 */ }
  return true;
}

function flushInp(): void {
  if (!worstInp) { return; }
  const payload = worstInp;
  worstInp = null;
  if (!takeInpDailySlot()) { return; }
  sendMetric(payload);
}

function watchLcp(): void {
  try {
    new PerformanceObserver(function (list) {
      const entries = list.getEntries();
      const last = entries[entries.length - 1];
      if (last) {
        sendMetric(Object.assign(basePayload(), { metric: 'LCP', value: Math.round(last.startTime) }));
      }
    }).observe({ type: 'largest-contentful-paint', buffered: true });
  } catch (e) { /* 지원하지 않는 브라우저 */ }
}

function keepWorst(list: PerformanceObserverEntryList): void {
  list.getEntries().forEach(function (entry: PerformanceEntry & { interactionId?: number }) {
    if (!entry.interactionId) { return; }
    const value = Math.round(entry.duration);
    if (worstInp && worstInp.value >= value) { return; }
    worstInp = Object.assign(basePayload(), { metric: 'INP', value: value });
  });
}

function watchInp(): void {
  try {
    new PerformanceObserver(keepWorst)
      .observe({ type: 'event', buffered: true, durationThreshold: 40 } as PerformanceObserverInit);
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'hidden') { flushInp(); }
    });
    window.addEventListener('pagehide', flushInp);
    // ERP 셸은 새로고침 없이 화면을 갈아 끼운다. 앞 화면 몫은 화면이 바뀔 때 보낸다.
    document.addEventListener('foms:erp-shell-fragment-swapped', flushInp);
  } catch (e) { /* 지원하지 않는 브라우저 */ }
}

// load 처리기가 도는 동안에는 loadEventEnd 가 아직 0 인 브라우저가 있어 setTimeout(0) 뒤에 잰다.
// 3초가 넘게 걸린 때만 무엇을 기다렸는지(단계별 시간 · 오래 걸린 파일 3개)를 함께 싣는다.
// 사진 주소 · 서명 · 주문 번호가 남지 않도록 우리 /static/ 파일만 경로를, 나머지는 확장자만 보낸다.
const SLOW_LOAD_MS = 3000;

function clampMs(x: number): number {
  const v = Math.round(x || 0);
  return v < 0 ? 0 : (v > 120000 ? 120000 : v);
}

function navBreakdown(nav: PerformanceNavigationTiming) {
  return {
    dns: clampMs(nav.domainLookupEnd - nav.domainLookupStart),
    conn: clampMs(nav.connectEnd - nav.connectStart),
    ttfb: clampMs(nav.responseStart - nav.requestStart),
    resp: clampMs(nav.responseEnd - nav.responseStart),
    dcl: clampMs(nav.domContentLoadedEventEnd),
    redir: clampMs(nav.redirectEnd - nav.redirectStart),
  };
}

function resourceUrl(name: string): URL | null {
  try { return new URL(name); } catch (err) { return null; }
}

function shownPath(u: URL | null): string {
  if (!u) { return '.none'; }
  if (u.origin === window.location.origin && u.pathname.indexOf('/static/') === 0 && u.pathname.length <= 200) {
    return u.pathname;
  }
  const ext = u.pathname.match(/\.[A-Za-z0-9]{1,8}$/);
  return ext ? ext[0] : '.none';
}

function resourceRow(e: PerformanceResourceTiming) {
  const u = resourceUrl(e.name);
  const host = u ? u.hostname : 'unknown';
  const kind = String(e.initiatorType || '').toLowerCase().replace(/[^a-z]/g, '').slice(0, 8) || 'other';
  return {
    h: /^[A-Za-z0-9.-]+$/.test(host) ? host : 'unknown',
    p: shownPath(u),
    d: clampMs(e.duration),
    s: clampMs(e.startTime),
    c: (e.transferSize === 0 && e.decodedBodySize > 0) ? 1 : 0,
    k: kind,
  };
}

function slowResources() {
  const entries = (performance.getEntriesByType('resource') as PerformanceResourceTiming[]).slice();
  entries.sort(function (a, b) { return b.duration - a.duration; });
  return entries.slice(0, 3).map(resourceRow);
}

function sendLoadMetric(): void {
  const nav = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming | undefined;
  if (!nav) { return; }
  const value = Math.round(nav.loadEventEnd || nav.duration || 0);
  if (value <= 0) { return; }
  const payload: Timed & { nav?: unknown; slow?: unknown } = Object.assign(basePayload(), { metric: 'LOAD', value: value });
  if (value >= SLOW_LOAD_MS) {
    try {
      payload.nav = navBreakdown(nav);
      payload.slow = slowResources();
    } catch (e) { /* 나눠 재지 못하면 숫자만 보낸다 */ }
  }
  sendMetric(payload);
}

function watchLoad(): void {
  if (document.readyState === 'complete') {
    setTimeout(sendLoadMetric, 0);
    return;
  }
  window.addEventListener('load', function () {
    setTimeout(sendLoadMetric, 0);
  });
}

let lastPressAt = 0;

const clock = (): number => (performance && typeof performance.now === 'function') ? performance.now() : Date.now();

/** 누른 때부터 셸이 화면을 바꿀 때까지를 열에 한 번만 보낸다. */
function sendSwapMetric(): void {
  if (!lastPressAt) { return; }
  const delta = clock() - lastPressAt;
  lastPressAt = 0; // 한 번 누른 것으로는 한 번만 잰다.
  // 음수이거나 너무 크면 뒤로 가기나 오래전에 누른 것이라 버린다.
  if (delta <= 0 || delta > 20000) { return; }
  if (Math.random() >= 0.1) { return; }
  sendMetric(Object.assign(basePayload(), { metric: 'SWAP', value: Math.round(delta) }));
}

function watchSwap(): void {
  document.addEventListener('pointerdown', function () {
    lastPressAt = clock();
  }, { passive: true, capture: true });
  // 뒤로 가기로 바뀐 화면은 앞서 누른 것과 상관이 없으니 누른 때를 지운다.
  window.addEventListener('popstate', function () {
    lastPressAt = 0;
  });
  document.addEventListener('foms:erp-shell-fragment-swapped', sendSwapMetric);
}

if ('PerformanceObserver' in window) {
  watchLcp();
  watchInp();
}
watchLoad();
if (!page.__FOMS_RUM_SWAP_BOUND) {
  page.__FOMS_RUM_SWAP_BOUND = true;
  watchSwap();
}

export {};
