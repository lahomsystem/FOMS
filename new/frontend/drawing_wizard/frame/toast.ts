/**
 * 알림 쌓기. 같은 글은 '(5)'처럼 수만 올리고, `key` 가 같은 알림은 그 하나를 고쳐 쓰며, 한 번에 세 개까지만 띄운다.
 * 창(<dialog>)이 열려 있으면 그 창 안에 띄운다. 창은 브라우저의 맨 위 층에 올라가서, 밖에 둔 알림은 그 밑에 깔린다.
 */

export interface ToastOptions {
  /** 같은 이름의 알림이 떠 있으면 새로 띄우지 않고 그것을 고친다. */
  key?: string;
  /** 오류 알림은 × 를 누를 때까지 남는다. */
  error?: boolean;
  /** 있으면 [다시 시도] 단추를 단다. */
  retry?: () => void;
}

/** 견주고 닫을 차례를 정하는 데 쓰는 값. */
interface Notice { text: string; key: string; error: boolean; retry: boolean; n: number; seq: number }

/** 떠 있는 알림. */
interface LiveNotice extends Notice { el: HTMLElement; textEl: Element; timer: number }

export const MAX = 3; // 한 번에 보이는 알림 수
const FADE_MS = 240; // .dws-toast 사라짐 전환(wizard.css)
const live: LiveNotice[] = [];
let seq = 0;
let homeHost: HTMLElement | null = null; // 원래 알림 자리(#dws-toast-host) — add 가 받는다

/** 알림 글 — 같은 글이 여러 번 왔으면 뒤에 '(n)'. */
export function label(text: string, n: number): string {
  return n > 1 ? text + ' (' + n + ')' : text;
}

/** 고쳐 쓸 알림의 자리 — key 가 있으면 같은 key, 없으면 같은 글·같은 종류(일반/오류, 다시 시도 단추 유무)이고
    key 가 없는 알림. 없으면 -1. */
export function findIndex(list: readonly Notice[], text: string, opts?: ToastOptions | null): number {
  const o = opts || {};
  const key = o.key ? String(o.key) : '';
  const retry = typeof o.retry === 'function';
  return list.findIndex(function (e) {
    return key ? e.key === key : !e.key && e.text === text && e.error === !!o.error && e.retry === retry;
  });
}

/** 알림 하나를 더 띄울 때 닫을 것 — 상한을 넘는 만큼, 마지막으로 고친 때가 이른 일반 알림부터, 모자라면 오류 알림. */
export function evictList<T extends Notice>(list: readonly T[], max: number): T[] {
  const over = list.length + 1 - max;
  if (over <= 0) { return []; }
  function bySeq(a: Notice, b: Notice): number { return a.seq - b.seq; }
  const plain = list.filter(function (e) { return !e.error; }).sort(bySeq);
  const errs = list.filter(function (e) { return e.error; }).sort(bySeq);
  return plain.concat(errs).slice(0, over);
}

function isModal(dlg: Element): boolean {
  try { return dlg.matches(':modal'); } catch { return true; }   // :modal 을 모르는 옛 브라우저 — 마법사 창은 모두 모달로 연다
}

/** 지금 맨 위 모달 창(없으면 null). */
function topModal(): Element | null {
  return Array.from(document.querySelectorAll('dialog[open]')).reverse().find(isModal) || null;
}

/** 모달 창 안의 알림 자리(처음이면 만든다). 창이 닫히면 남은 알림을 home 으로 돌린다. */
function modalHost(dlg: Element, home: HTMLElement): Element {
  const made = dlg.querySelector('.dws-toast-host-modal');
  if (made) { return made; }
  const h = document.createElement('div');
  h.className = 'dws-toast-host dws-toast-host-modal';
  h.setAttribute('aria-live', 'polite');
  dlg.appendChild(h);
  dlg.addEventListener('close', function () {
    while (h.firstChild) { home.appendChild(h.firstChild); }
  });
  return h;
}

function hostFor(home: HTMLElement): Element {
  const dlg = topModal();
  return dlg ? modalHost(dlg, home) : home;
}

/** 떠 있는 알림을 모두 지금 층(모달 창이 있으면 그 창 위, 없으면 원래 자리)으로 모은다. */
function gather(): void {
  if (!homeHost) { return; }
  const host = hostFor(homeHost);
  live.forEach(function (x) { if (x.el.parentNode !== host) { host.appendChild(x.el); } });
}

function textOf(msg: unknown): string { return String(msg || ''); } // `core/toast.ts` 가 화면에 쓰는 글과 같게

function detach(el: Element): void { if (el.parentNode) { el.parentNode.removeChild(el); } }

/** 알림을 닫는다. now 면 사라짐 전환 없이 바로 뺀다(같은 자리를 새 알림이 이어받을 때). */
function close(e: LiveNotice, now: boolean): void {
  const i = live.indexOf(e);
  if (i >= 0) { live.splice(i, 1); }
  if (e.timer) { window.clearTimeout(e.timer); e.timer = 0; }
  e.el.classList.remove('dws-toast-show');
  if (now) { detach(e.el); return; }
  window.setTimeout(function () { detach(e.el); }, FADE_MS);
}

/** 일반 알림은 ms 뒤 닫는다(고쳐 쓰면 처음부터 다시 잰다). 오류 알림은 × 를 누를 때까지 남는다. */
function arm(e: LiveNotice, ms: number): void {
  if (e.timer) { window.clearTimeout(e.timer); e.timer = 0; }
  if (!e.error && ms > 0) { e.timer = window.setTimeout(function () { close(e, false); }, ms); }
}

/** 같은 key·같은 글 알림이 떠 있으면 그것을 고쳐 쓰고 true. 일반 알림 자리에 오류가 오면 옛 것을 닫고 false(새로 띄운다). */
export function reuse(msg: unknown, opts: ToastOptions | null | undefined, ms: number): boolean {
  const o = opts || {};
  const text = textOf(msg);
  const e = live[findIndex(live, text, o)];
  if (!e) { return false; }
  if (e.error !== !!o.error) { close(e, true); return false; }
  e.n = e.text === text ? e.n + 1 : 1;
  e.text = text;
  e.seq = ++seq;
  e.textEl.textContent = label(text, e.n);
  gather();   // 그사이 모달 창이 열렸으면 고친 알림도 그 위로
  arm(e, ms);
  return true;
}

/** 새 알림(el, 마법사가 만든 .dws-toast)을 띄운다 — 상한 넘는 몫을 닫고, 모달 창이 열려 있으면 그 창 위 자리로.
    home 은 #dws-toast-host. 오류 알림이면 opts.error, 글 칸이 따로 있으면 .dws-toast-text 를 고쳐 쓴다. */
export function add(home: HTMLElement | null, el: HTMLElement, msg: unknown, opts: ToastOptions | null | undefined, ms: number): HTMLElement {
  const o = opts || {};
  evictList(live, MAX).forEach(function (x) { close(x, true); });
  const e: LiveNotice = {
    el: el,
    textEl: el.querySelector('.dws-toast-text') || el,
    text: textOf(msg), key: o.key ? String(o.key) : '', error: !!o.error, retry: typeof o.retry === 'function',
    n: 1, seq: ++seq, timer: 0
  };
  live.push(e);
  homeHost = home || homeHost;
  gather();   // 새 알림과 떠 있던 알림을 같은 층으로(새 것은 맨 아래)
  window.requestAnimationFrame(function () { el.classList.add('dws-toast-show'); });
  arm(e, ms);
  return el;
}

/** 알림 하나를 닫는다(오류 알림의 ×·다시 시도). */
export function remove(el: Element): boolean {
  const e = live.find(function (one) { return one.el === el; });
  if (!e) { return false; }
  close(e, false);
  return true;
}

/** key 알림을 닫는다(일괄 작업이 끝나 마무리 알림이 뜨기 직전 — 진행 알림이 남지 않게). */
export function drop(key: string): void {
  const k = String(key || '');
  live.filter(function (e) { return k && e.key === k; }).forEach(function (e) { close(e, false); });
}
