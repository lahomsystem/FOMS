/**
 * 옛 네이버 창 스크립트와 새 스크립트를 같은 주문 화면에서 똑같이 눌러 보고 견준다.
 * 보낸 요청 · 물음 · 복사한 글 · 바뀐 화면을 차례대로 적어 두 쪽이 같은지 본다. 이름과 번호는 모두 지어낸 것이다.
 */

import { expect, vi } from 'vitest';
import oldCoupon from '../../../static/js/orders/erp-naver-coupon.js?raw';
import oldDock from '../../../static/js/orders/erp-naver-dock.js?raw';
import { nextTurn } from '../support/turn';

export interface Setup {
  /** `#naver-origin-data` 에 실을 값. 글이면 그대로 싣는다. */
  payload: unknown;
  /** 주문 폼의 제품 줄. */
  items?: string;
  /** 주문 틀의 너비. */
  width?: number;
  /** 물음 창에서 누를 것. 적지 않으면 '확인'이다. */
  confirms?: boolean[];
  /** 저장할 때마다의 답. 여럿이면 차례로 주고 마지막 것을 되풀이한다. `cut` 은 끊긴 것이다. */
  answers?: (object | 'cut')[];
  /** 처음에는 주문 화면이 없다. `arrive` 로 끼워 넣는다. */
  isLate?: boolean;
  phone?: boolean;
  /** `arrive` 로 온 화면에서 빼 둘 요소의 id. */
  without?: string;
}

export interface Side {
  click(selector: string): Promise<void>;
  /** 칸에 적고 알린다. */
  fill(selector: string, value: string): Promise<void>;
  check(selector: string, on: boolean): Promise<void>;
  focus(selector: string): Promise<void>;
  key(key: string): Promise<void>;
  wait(ms: number): Promise<void>;
  /** 주문 틀의 너비가 바뀐다. */
  resize(width: number): Promise<void>;
  /** 계산기를 펴고 접는다. */
  split(open: boolean): Promise<void>;
  /** 셸이 다른 주문을 끼워 넣는다. */
  arrive(setup: Setup): Promise<void>;
  leave(): Promise<void>;
  /** 글자를 끌어 고른다. */
  select(text: string): void;
  snap(name: string): void;
}

type Listener = [EventTarget, string, EventListenerOrEventListenerObject | null, boolean | AddEventListenerOptions | undefined];

const DRAWN = 'pane drawer'.split(' ').map((name) => `<div class="erp-naver-dock-mount" data-naver-dock-mount="${name}"></div>`);

/** `templates/naver_dock/origin.html` 이 그리는 모양. */
function origin(payload: unknown): string {
  const text = typeof payload === 'string' ? payload : JSON.stringify(payload).replace(/</g, '\\u003c');
  return `<script type="application/json" id="naver-origin-data">${text}</script>
    <div class="erp-naver-dock-pane d-none" id="erpNaverDockPane">${DRAWN[0]}</div>
    <button type="button" class="btn erp-naver-dock-fab d-none" id="erpNaverDockFab" aria-expanded="false">
      <span class="badge erp-naver-dock-fab-badge d-none"></span></button>
    <div class="erp-naver-dock-drawer" id="erpNaverDockDrawer" aria-hidden="true">${DRAWN[1]}</div>`;
}

function coupon(phone: boolean): string {
  const icon = '<button type="button" id="erp-coupon-icon" aria-expanded="false" hidden></button>';
  const line = '<div id="erp-coupon-line" hidden></div>';
  return `${phone ? `<div class="erp-coupon-row" hidden>${icon}${line}</div>` : icon + line}<div id="erp-coupon-box" hidden></div>`;
}

function orderScreen({ payload, items = '', phone = false }: Setup): string {
  return `<div id="erpEditShell" class="erp-edit-shell"><div id="form">${items}${coupon(phone)}
    <button type="button" id="chip" data-naver-dock-open><span class="erp-naver-dock-fab-badge d-none"></span></button></div>${origin(payload)}</div>`;
}

const classes = new WeakMap<Node, string>();

/** 흉내 화면은 클래스가 그대로여도 바뀌었다고 알린다. 진짜 브라우저처럼 정말 바뀐 것만 알린다. */
function isChange({ type, target }: MutationRecord): boolean {
  if (type !== 'attributes') return true;
  const now = (target as Element).className;
  const isNew = classes.get(target) !== now;
  classes.set(target, now);
  return isNew;
}

/** 옛 스크립트의 지켜보기가 다음 시험까지 남지 않도록 적어 두었다가 끊는다. */
function trackWatchers(widths: { run: () => void }[]): () => void {
  const watchers: { disconnect(): void }[] = [];
  const Real = window.MutationObserver;
  vi.stubGlobal('MutationObserver', class extends Real {
    constructor(run: MutationCallback) {
      super((records, watcher) => { if (records.some(isChange)) run(records, watcher); });
      watchers.push(this);
    }
  });
  vi.stubGlobal('ResizeObserver', class {
    private readonly entry: { run: () => void };

    constructor(run: () => void) { this.entry = { run }; }

    observe(): void { widths.push(this.entry); this.entry.run(); }

    disconnect(): void { widths.splice(0, widths.length, ...widths.filter((one) => one !== this.entry)); }
  });
  return () => { watchers.forEach((watcher) => { watcher.disconnect(); }); };
}

function trackListeners(): () => void {
  const added: Listener[] = [];
  const real = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((name: string, run: EventListenerOrEventListenerObject | null, options?: boolean | AddEventListenerOptions) => {
    added.push([document, name, run, options]);
    real(name, run as EventListener, options);
  });
  return () => {
    spy.mockRestore();
    added.forEach(([target, name, run, options]) => { target.removeEventListener(name, run as EventListener, options); });
  };
}

function fakeFetch(answers: (object | 'cut')[], log: string[]) {
  let asked = 0;
  return async (url: string, init: RequestInit = {}): Promise<Response> => {
    log.push(`요청 ${init.method ?? 'GET'} ${url} ${String(init.body)} ${JSON.stringify(init.headers)}`);
    const answer = answers[Math.min(asked, answers.length - 1)] ?? { success: true };
    asked += 1;
    if (answer === 'cut') throw new TypeError('Failed to fetch');
    return new Response(JSON.stringify(answer), { headers: { 'Content-Type': 'application/json' } });
  };
}

function stubs(setup: Setup, log: string[]): void {
  const confirms = [...(setup.confirms ?? [])];
  vi.stubGlobal('fetch', fakeFetch(setup.answers ?? [], log));
  vi.stubGlobal('confirm', (text: string) => { log.push(`물음 ${text}`); return confirms.length ? confirms.shift() : true; });
  vi.stubGlobal('getSelection', () => '');
  vi.spyOn(navigator.clipboard, 'writeText').mockImplementation(async (text: string) => { log.push(`복사 ${text}`); });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  Element.prototype.scrollIntoView = function scroll(this: Element, how?: unknown) { log.push(`부르기 ${this.id} ${JSON.stringify(how)}`); };
}

/** 칸에 적힌 값과 켠 것은 HTML 글에 나오지 않으므로 따로 적는다. */
function pictureOf(): string {
  const boxes = Array.from(document.querySelectorAll<HTMLInputElement>('input, select, button, option'), (box) =>
    `${box.tagName}#${box.id}.${box.className} ${box.value}|${String(box.checked)}|${String(box.disabled)}|${box.title}`);
  return [document.documentElement.outerHTML, ...boxes, `초점 ${document.activeElement?.id ?? ''}`].join('\n');
}

async function settle(): Promise<void> {
  for (let turn = 0; turn < 14; turn += 1) await nextTurn();
}

function setWidth(width: number): void {
  const shell = document.getElementById('erpEditShell');
  if (shell) Object.defineProperty(shell, 'clientWidth', { configurable: true, value: width });
}

function handOf(log: string[], widths: { run: () => void }[]): Side {
  const need = (selector: string): HTMLInputElement => {
    const found = document.querySelector<HTMLInputElement>(selector);
    if (!found) throw new Error(`화면에 ${selector} 이 없습니다.`);
    return found;
  };
  const after = async (what: string): Promise<void> => { await settle(); log.push(`── ${what}`, pictureOf()); };
  return {
    async click(selector) {
      need(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      await after(`누름 ${selector}`);
    },
    async fill(selector, value) {
      need(selector).value = value;
      need(selector).dispatchEvent(new Event('change', { bubbles: true }));
      await after(`적음 ${selector}`);
    },
    async check(selector, on) {
      need(selector).checked = on;
      need(selector).dispatchEvent(new Event('change', { bubbles: true }));
      await after(`켬 ${selector}`);
    },
    async focus(selector) {
      need(selector).dispatchEvent(new FocusEvent('focusin', { bubbles: true }));
      await after(`초점 ${selector}`);
    },
    async key(key) {
      document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
      await after(`글쇠 ${key}`);
    },
    async wait(ms) { vi.advanceTimersByTime(ms); await after(`${ms}ms 뒤`); },
    async resize(width) { setWidth(width); [...widths].forEach(({ run }) => { run(); }); await after(`너비 ${width}`); },
    async split(open) { need('#erpEditShell').classList.toggle('is-wdc-split-open', open); await after(`계산기 ${String(open)}`); },
    async arrive(setup) {
      const holder = document.createElement('main');
      holder.innerHTML = orderScreen(setup);
      if (setup.without) holder.querySelector(`#${setup.without}`)?.remove();
      document.body.textContent = '';
      document.body.appendChild(holder);
      setWidth(setup.width ?? 1000);
      await after('다른 주문');
    },
    async leave() { document.body.textContent = ''; await after('나감'); },
    select(text) { vi.stubGlobal('getSelection', () => text); },
    snap(name) { log.push(`── ${name}`, pictureOf()); },
  };
}

async function run(isOld: boolean): Promise<void> {
  if (isOld) {
    new Function(oldDock)();
    new Function(oldCoupon)();
    return;
  }
  vi.resetModules();
  await import('../../../frontend/naver_dock/main');
}

async function play(isOld: boolean, setup: Setup, act: (side: Side) => Promise<void>): Promise<string[]> {
  const log: string[] = [];
  const widths: { run: () => void }[] = [];
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  document.body.innerHTML = setup.isLate ? '' : orderScreen(setup);
  setWidth(setup.width ?? 1000);
  stubs(setup, log);
  const stopWatching = trackWatchers(widths);
  const stopListening = trackListeners();
  try {
    await run(isOld);
    await settle();
    log.push('── 처음', pictureOf());
    await act(handOf(log, widths));
  } finally {
    stopListening();
    stopWatching();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.useRealTimers();
    Reflect.deleteProperty(window, '__fomsNaverDockMounted');
    Reflect.deleteProperty(window, 'fomsHub');
    document.body.innerHTML = '';
  }
  return log;
}

/** 두 쪽에서 똑같이 해 보고 같은지 본다. 돌려주는 것은 새 쪽의 기록에서 화면 글을 뺀 것이다. */
export async function same(setup: Setup, act: (side: Side) => Promise<void> = async () => undefined): Promise<string[]> {
  const before = await play(true, setup, act);
  const after = await play(false, setup, act);
  expect(after).toEqual(before);
  return after.filter((line) => /^(요청|물음|복사|부르기)/.test(line));
}

/** 새 스크립트만 돌려 처음 화면을 본다. */
export async function newPicture(setup: Setup): Promise<string> {
  return (await play(false, setup, async () => undefined)).join('\n');
}
