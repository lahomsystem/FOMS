/** 보내기 · 수정 화면이 함께 쓰는 것. 알림 글과 경고 목록, 서버에 묻기, 글에 맞춰 늘어나는 글 칸. */

export type Kind = 'success' | 'info' | 'secondary' | 'warning' | 'danger';

/** 서버에 물은 결과. 닿지 못했거나 답을 읽지 못하면 `data` 가 비고 `error` 에 화면 글이 든다. */
export interface Result<T> {
  ok: boolean;
  data: T | null;
  error: string;
}

/** 보내기 전에 사람이 볼 까닭 한 줄. */
export interface Warning {
  reason?: string;
  count?: number;
}

interface Payload<T> {
  success?: boolean;
  data?: T | null;
  error?: string;
}

/** 글 칸 높이 — 글 높이(scrollHeight) + 위아래 테두리, 최대 높이(px, 없으면 NaN)를 넘으면 최대 높이에서 멈추고 스크롤. */
export function fitSize(scrollHeight: number, border: number, maxPx: number): { height: number; capped: boolean } {
  const want = Math.ceil((scrollHeight || 0) + (border || 0));
  const capped = isFinite(maxPx) && maxPx > 0 && want > maxPx;
  return { height: capped ? maxPx : want, capped: capped };
}

// 권한이 없는 사람이 보는 화면에는 이 자리가 없다. 그때는 startScreen 이 아래 함수를 하나도 부르지 않는다.
export const root = document.querySelector<HTMLElement>('[data-cs-send]')!;

export function data(name: string): string {
  return root.getAttribute('data-' + name) || '';
}

function reveal(): void {
  const spot = root.querySelector('[data-cs-send-notice]');
  if (!spot || typeof spot.scrollIntoView !== 'function') return;
  try {
    spot.scrollIntoView({ block: 'nearest', behavior: 'smooth' });  // 이미 보이면 움직이지 않는다
  } catch (err) {
    spot.scrollIntoView(false);
  }
}

export function message(kind: Kind, text?: string): void {
  const box = root.querySelector('[data-cs-send-msg]');
  if (!box) return;
  box.className = 'alert cs-send__msg alert-' + kind;
  box.textContent = text as string | null;
  reveal();
}

export function showList(items?: readonly Warning[]): void {
  const list = root.querySelector('[data-cs-send-warnings]');
  if (!list) return;
  while (list.firstChild) list.removeChild(list.firstChild);
  (items || []).forEach(function (item) {
    const li = document.createElement('li');
    li.textContent = (item && item.reason ? item.reason : '확인 필요') + (item && item.count! > 1 ? ' (' + item.count + '곳)' : '');
    list.appendChild(li);
  });
  list.classList.toggle('d-none', !(items && items.length));
}

/** 서버에 묻는다. 닿지 못했거나 답을 읽지 못해도 던지지 않고 화면에 보일 글을 돌려준다. */
export async function ask<T>(url: string, init: RequestInit, unreadable: string): Promise<Result<T>> {
  let response: Response;
  let payload: Payload<T> | null = null;
  try {
    response = await fetch(url, init);
  } catch (err) {
    return { ok: false, data: null, error: '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.' };
  }
  try {
    payload = await response.json();
  } catch (err) {
    return { ok: false, data: null, error: unreadable };
  }
  if (!payload || typeof payload !== 'object') return { ok: false, data: null, error: unreadable };
  return { ok: payload.success === true, data: payload.data || null, error: payload.error || '' };
}

export function call<T>(url: string, body: object | null): Promise<Result<T>> {
  return ask(url, {
    method: body ? 'POST' : 'GET',
    credentials: 'same-origin',
    headers: body ? { 'Content-Type': 'application/json', 'Accept': 'application/json' } : { 'Accept': 'application/json' },
    body: body ? JSON.stringify(body) : undefined
  }, '응답을 읽지 못했어요. 화면을 다시 열어 주세요.');
}

export function wait(ms: number): Promise<void> {
  return new Promise(function (resolve) { window.setTimeout(resolve, ms); });
}

function fit(el: HTMLElement): void {
  const y = window.pageYOffset;
  el.style.height = 'auto';  // 줄어든 글도 다시 재도록 한 번 풀었다가 잰다
  const cs = window.getComputedStyle(el);
  const border = (parseFloat(cs.borderTopWidth) || 0) + (parseFloat(cs.borderBottomWidth) || 0);
  const size = fitSize(el.scrollHeight, border, parseFloat(cs.maxHeight));
  el.style.height = size.height + 'px';
  el.classList.toggle('is-fit', !size.capped);  // 최대 높이 아래면 스크롤 막대를 숨긴다(넘으면 CSS 기본 auto)
  if (window.pageYOffset !== y) window.scrollTo(window.pageXOffset, y);
}

const grows = Array.from(document.querySelectorAll<HTMLElement>('[data-cs-autosize]'));
let fitQueued = false;

function fitAll(): void {
  fitQueued = false;
  grows.forEach(fit);
}

function onResize(): void {
  if (fitQueued) return;
  fitQueued = true;
  window.requestAnimationFrame(fitAll);  // 폭이 바뀌면 줄 나눔이 바뀐다
}

/** 글 칸이 글에 맞춰 늘어나게 한다. */
export function growWithText(): void {
  grows.forEach(function (el) {
    el.addEventListener('input', function () { fit(el); });  // 입력 · 붙여넣기 · 지우기 모두 input 이 온다
    el.addEventListener('paste', function () { window.setTimeout(function () { fit(el); }, 0); });
  });
  window.addEventListener('resize', onResize);
  fitAll();
}
