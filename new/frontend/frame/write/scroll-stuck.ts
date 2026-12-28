/**
 * 위아래로 밀어도 화면이 안 움직이는 순간을 /api/foms/rum 에 'STUCK' 한 줄로 보낸다.
 * 그 순간의 잠금 표시(html · body class) · overflow · 열린 창 · 손가락 아래 요소 이름만 담고, 사람 · 주문 정보는 담지 않는다.
 * 한 화면에 한 번, 한 탭에서 세 번까지만 보낸다.
 * 다음은 멈춤이 아니라서 보내지 않는다.
 *  - 창이 열려 있을 때. 뒤 화면은 일부러 고정한 것이고, 창 위에서 쓸어내리는 것은 닫으려는 손짓이다.
 *  - 아래 탭 줄처럼 고정된(position: fixed) 곳에서 밀기 시작했을 때. 원래 화면이 따라 움직이지 않는다.
 *  - 손을 뗀 뒤 화면이 바뀌어 내릴 것이 없어졌을 때.
 * 창은 닫혔는데 잠금 표시만 남은 멈춤은 잡힌다.
 */

interface Kept { el: Element; top: number }
interface Swipe { x: number; y: number; sy: number; parents: Kept[]; under: string }

const ENDPOINT = '/api/foms/rum';
const MIN_SWIPE_PX = 60;
const SESSION_KEY = 'foms-scroll-stuck-sent';
const SESSION_MAX = 3;
const OVERLAYS = 'dialog[open], .modal.show, .offcanvas.show, [aria-modal="true"], [role="dialog"], [role="alertdialog"]';
const NAME_BAD = /[^\w\-#. :]/g;
let sentThisPage = false;
let start: Swipe | null = null;

function clean(text: unknown, limit: number): string { return String(text || '').replace(NAME_BAD, '').slice(0, limit); }

function nameOf(el: Element | null): string {
  if (!el || !el.tagName) return '';
  const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
  return clean(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : ''), 80);
}

function visible(el: HTMLElement): boolean { return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length); }

// 닫힌 창도 문서에 남아 화면 밖으로 밀려 있거나 visibility: hidden 이라, 정말 보이는 것만 고른다.
function openOverlays(): HTMLElement[] {
  return Array.prototype.filter.call(document.querySelectorAll(OVERLAYS), function (el: HTMLElement) {
    if (el.getAttribute('aria-hidden') === 'true' || !visible(el)) return false;
    const cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none';
  }) as HTMLElement[];
}

function inFixed(el: Element): boolean {
  for (let n: Element | null = el; n && n.nodeType === 1 && n !== document.body; n = n.parentElement) {
    if (getComputedStyle(n).position === 'fixed') return true;
  }
  return false;
}

function scrollParents(el: Element): Kept[] {
  const list: Kept[] = [];
  for (let n: Element | null = el; n && n !== document.body && n.nodeType === 1; n = n.parentElement) {
    if (n.scrollHeight > n.clientHeight + 2) list.push({ el: n, top: n.scrollTop });
  }
  return list;
}

function sessionCount(add: boolean): number {
  try {
    const n = Number(window.sessionStorage.getItem(SESSION_KEY)) || 0;
    if (add) window.sessionStorage.setItem(SESSION_KEY, String(n + 1));
    return n;
  } catch (e) { return add ? 0 : SESSION_MAX; }
}

function send(dy: number, under: string): void {
  sentThisPage = true;
  sessionCount(true);
  const root = document.scrollingElement || document.documentElement;
  const overlays = openOverlays().slice(0, 5).map(nameOf);
  const body = {
    metric: 'STUCK',
    value: Math.min(120000, Math.round(performance.now())),
    path: window.location.pathname,
    viewport: window.innerWidth + 'x' + window.innerHeight,
    stuck: {
      html: clean(document.documentElement.className, 200),
      body: clean(document.body.className, 200),
      hov: getComputedStyle(document.documentElement).overflowY,
      bov: getComputedStyle(document.body).overflowY,
      ov: overlays,
      under: under,
      y: Math.round(window.scrollY),
      max: Math.round(root.scrollHeight - window.innerHeight),
      dy: Math.round(dy),
    },
  };
  navigator.sendBeacon(ENDPOINT, new Blob([JSON.stringify(body)], { type: 'application/json' }));
}

function onTouchStart(ev: TouchEvent): void {
  if (sentThisPage || ev.touches.length !== 1 || sessionCount(false) >= SESSION_MAX) { start = null; return; }
  const p = ev.touches[0]!;
  const target = ev.target as Element;
  if (inFixed(target)) { start = null; return; } // 아래 탭 줄 · 떠 있는 단추에서 시작한 손짓
  start = { x: p.clientX, y: p.clientY, sy: window.scrollY, parents: scrollParents(target), under: nameOf(target) };
}

/** 내릴 것이 있는데도 화면과 안쪽 칸이 그대로이고 열린 창도 없는지 본다. */
function stayedStill(s: Swipe, dy: number, root: Element): boolean {
  const maxY = root.scrollHeight - window.innerHeight;
  if (maxY < 40) return false; // 내릴 것이 없는 화면
  if (dy < 0 ? s.sy >= maxY - 2 : s.sy <= 2) return false; // 이미 끝에 닿아 있었다
  if (Math.abs(window.scrollY - s.sy) > 1) return false;
  if (s.parents.some(function (it) { return Math.abs(it.el.scrollTop - it.top) > 1; })) return false; // 안쪽 칸이 움직였다
  return !openOverlays().length; // 창이 열려 있으면 뒤 화면이 고정된 것이 맞다
}

/** 손을 떼고 0.4초 안에 밀리던 힘으로라도 움직이면 멈춤이 아니다. */
function sendIfStill(s: Swipe, dy: number, root: Element): void {
  window.setTimeout(function () {
    if (sentThisPage || Math.abs(window.scrollY - s.sy) > 1) return;
    if (root.scrollHeight - window.innerHeight < 40) return; // 그사이 화면이 바뀌어 내릴 것이 없다
    send(dy, s.under);
  }, 400);
}

function onTouchEnd(ev: TouchEvent): void {
  const s = start;
  start = null;
  if (!s || !ev.changedTouches.length) return;
  const p = ev.changedTouches[0]!;
  const dy = p.clientY - s.y;
  if (Math.abs(dy) < MIN_SWIPE_PX || Math.abs(dy) < Math.abs(p.clientX - s.x) * 2) return;
  const root = document.scrollingElement || document.documentElement;
  if (stayedStill(s, dy, root)) sendIfStill(s, dy, root);
}

// 손가락으로 쓰는 기기에서만 듣는다.
if ('ontouchstart' in window && !!navigator.sendBeacon) {
  document.addEventListener('touchstart', onTouchStart, { passive: true });
  document.addEventListener('touchend', onTouchEnd, { passive: true });
}

export {};
