/** 옛 AS 화면 스크립트와 새 스크립트를 같은 화면에서 같은 동작으로 돌려 견준다. */
import { readFileSync } from 'node:fs';

import { afterEach, expect, vi } from 'vitest';

import { json } from '../support/server';
import { nextTurn } from '../support/turn';

export { cut, json, page } from '../support/server';

const OLD_SCRIPT = readFileSync('static/js/cs/as-dashboard.js', 'utf8').replace(/\r\n/g, '\n');
/** 시험의 오늘. */
const NOW = new Date('2026-12-15T01:00:00Z');
const TICKING = ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date'] as const;
/** 스크립트가 "한 번만 켰다"고 적어 두거나 밖에 내놓는 이름. 다음 화면을 켜기 전에 지운다. */
const LEFT_NAMES = /^_*(foms|FOMS|Foms|AS_|as[A-Z])|AttachmentFromCategoryAs$|AttachmentCategoryAs$/;
const SETTINGS = { success: true, settings: { construction_workers: ['김철수', '이영희'], as_technicians: ['홍길동'] } };

type Answer = () => Response | Promise<Response>;
/** 답 하나, 또는 차례대로 줄 답 여럿. 마지막 답은 계속 쓴다. */
export type Answers = Record<string, Answer | Answer[]>;

/** 시계를 `ms` 만큼 돌린 뒤에야 오는 답. */
export function late(ms: number, answer: () => Response): Answer {
  return () => new Promise((resolve) => { setTimeout(() => { resolve(answer()); }, ms); });
}

export interface Options {
  html: string;
  answers?: Answers;
  /** 화면 주소의 물음표 뒤. */
  query?: string;
  /** 확인 창에서 고를 답. 정하지 않으면 '확인'이다. */
  confirms?: boolean[];
  /** 까닭을 묻는 창에 적을 글. 취소는 null 이다. */
  reason?: string | null;
  /** 창 너비가 PC 이면 참(기본). */
  wide?: boolean;
  /** PC 표가 가려진 화면이면 참. */
  hidden?: boolean;
  /** 옛 화면에서 문서마다 한 번만 싣는 다른 옛 스크립트의 파일 이름. 옛것을 돌릴 때만 싣는다. */
  scripts?: string[];
  /** 다른 스크립트가 내놓는 것. 적는 목록을 받아 만든다. */
  tools?: (note: (what: string, detail?: unknown) => void) => Record<string, unknown>;
  /** 참이면 태그 옆의 빈칸은 견주지 않는다. 줄바꿈으로 낸 틈과 빈칸으로 낸 틈이 섞인 화면에 쓰고, 틈은 글로 따로 견준다. */
  looseGaps?: boolean;
  /** 화면을 떠난 뒤에도 새 스크립트가 듣고 있어야 하는 이벤트. 다른 화면에 남은 창을 닫는 듣기처럼 옛것도 남기는 것만 적는다. */
  leftOver?: string[];
  /** 스크립트를 켜기 전에 할 일. */
  before?: () => void;
}

export interface Stage {
  /** 지금 화면을 적어 둔다. */
  keep(): void;
  /** 지금까지 일어난 일. */
  log(): unknown[];
  settle(): Promise<void>;
  /** 시계를 돌린다. */
  pass(ms: number): Promise<void>;
  press(selector: string): Promise<void>;
  /** 값을 넣고 알린다. */
  put(selector: string, value: string, ...events: string[]): Promise<void>;
  key(selector: string, name: string, more?: KeyboardEventInit): Promise<void>;
  /** 이벤트 하나를 보낸다. 막혔으면 거짓이다. */
  send(selector: string, event: Event): Promise<boolean>;
  /** 셸처럼 본문만 갈아 끼운다. body 에 따로 붙은 창은 남고, AS 화면이면 스크립트가 처음부터 다시 돈다. */
  swap(html: string): Promise<void>;
}

export interface Seen {
  log: unknown[];
  screens: string[];
}

function bodyOf(body: BodyInit | null | undefined): unknown {
  if (typeof body === 'string') return JSON.parse(body);
  if (!(body instanceof FormData)) return body ?? null;
  return [...body.entries()].map(([name, value]) => [name, typeof value === 'string' ? value : `파일 ${value.name}`]);
}

function headersOf(headers: HeadersInit | undefined): string[] {
  return [...new Headers(headers).entries()].map(([name, value]) => `${name.toLowerCase()}: ${value}`).sort();
}

/** 옛 화면은 `style.display` 로, 새 화면은 `hidden` 으로 감추는 자리. 감췄는지만 견준다. */
const COVERED = ['scheduleSortTabs', 'scheduleSearchRadiusBadge', 'scheduleMapLink', 'scheduleSearchFallbackAlert', 'as-modal-upload-status'];

function coveredIn(root: ParentNode): HTMLElement[] {
  return COVERED.flatMap((id) => [...root.querySelectorAll<HTMLElement>(`#${id}`)]);
}

/** 화면 전체를 글로 옮긴다. 보이지 않는 줄바꿈과 스크립트를 켰다는 표시는 빼고, 속성은 이름 차례로 적는다. */
function snapshot(): string {
  const copy = document.body.cloneNode(true) as HTMLElement;
  const fields = [...document.body.querySelectorAll<HTMLInputElement>('input, select, textarea, button')];
  copy.querySelectorAll('input, select, textarea, button').forEach((field, index) => {
    const live = fields[index];
    if (!live) return;
    field.setAttribute('now', `${live.type === 'file' ? live.files?.length : live.value}|${live.checked === true}|${live.disabled}`);
    if (live === document.activeElement) field.setAttribute('focused', '');
  });
  for (const element of coveredIn(copy)) {
    const away = element.hidden !== false || element.style.display === 'none';
    element.style.display = '';
    element.toggleAttribute('hidden', away);
  }
  copy.querySelectorAll('[data-started]').forEach((root) => root.removeAttribute('data-started'));
  // 열 너비 손잡이를 달았다는 표시. 새 화면은 늘 달지만 옛 쪽은 그 옛 스크립트를 실어야 단다.
  copy.querySelectorAll('[data-as-resize-bound]').forEach((table) => table.removeAttribute('data-as-resize-bound'));
  copy.querySelectorAll('*').forEach((element) => {
    if (element.getAttribute('class')?.trim() === '') element.removeAttribute('class');
    if (element.getAttribute('style')?.trim() === '') element.removeAttribute('style');
    const attributes = [...element.attributes].sort((a, b) => a.name.localeCompare(b.name));
    for (const { name } of attributes) element.removeAttribute(name);
    for (const { name, value } of attributes) element.setAttribute(name, value);
  });
  return copy.innerHTML.replace(/\s*\n\s*/g, '').replace(/ +/g, ' ').replace(/></g, '>\n<');
}

/** `document` 와 `window` 에 단 것을 적어 두었다가 한꺼번에 뗀다. 옛 스크립트는 스스로 떼지 않는 것이 있다. */
function watchListeners(): { left(): string[]; dropAll(): void } {
  const live: { target: EventTarget; name: string; handler: unknown; options: unknown }[] = [];
  const spies = [document, document.body, window].flatMap((target) => {
    const add = target.addEventListener.bind(target);
    const drop = target.removeEventListener.bind(target);
    const added = vi.spyOn(target as Document, 'addEventListener').mockImplementation((name: string, handler: unknown, options?: unknown) => {
      live.push({ target, name, handler, options });
      add(name, handler as EventListener, options as AddEventListenerOptions);
    });
    const dropped = vi.spyOn(target as Document, 'removeEventListener').mockImplementation((name: string, handler: unknown, options?: unknown) => {
      const at = live.findIndex((one) => one.target === target && one.name === name && one.handler === handler);
      if (at >= 0) live.splice(at, 1);
      drop(name, handler as EventListener, options as EventListenerOptions);
    });
    return [added, dropped];
  });
  return {
    left: () => live.map((one) => one.name),
    dropAll: () => {
      for (const one of [...live]) one.target.removeEventListener(one.name, one.handler as EventListener, one.options as EventListenerOptions);
      for (const spy of spies) spy.mockRestore();
    },
  };
}

function fakeServer(answers: Answers, log: unknown[], missing: string[]): void {
  const waiting = new Map(Object.entries({ 'GET /api/erp/shipment-settings': json(SETTINGS), ...answers })
    .map(([route, answer]) => [route, Array.isArray(answer) ? [...answer] : [answer]]));
  vi.stubGlobal('fetch', async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), 'https://foms.test');
    const route = `${init.method ?? 'GET'} ${url.pathname}`;
    log.push([route, url.search, bodyOf(init.body), headersOf(init.headers)]);
    const queue = waiting.get(route);
    if (!queue) missing.push(route);
    const answer = queue && queue.length > 1 ? queue.shift() : queue?.[0];
    if (!answer) throw new Error(`답을 정하지 않은 요청입니다: ${route}`);
    return answer();
  });
}

interface Piece {
  dispose?(): void;
}

/**
 * 알림이 뜰 때의 글과 색, 열린 창을 적는다. 알림은 떠 있던 시간이 지나 스스로 닫힐 때도 적는다.
 * 부트스트랩처럼 요소마다 처음 만든 하나를 이어 쓰고, 버린 것은 띄우면 멈춘다.
 */
function fakeBootstrap(log: unknown[]): object {
  const shown = (kind: string) => {
    const made = new Map<Element, Piece>();
    return class {
      static getInstance(element: Element): object | null { return made.get(element) ?? null; }
      static getOrCreateInstance(element: Element, options?: object): object { return made.get(element) ?? new this(element, options); }
      private element: Element | null;
      private timer: ReturnType<typeof setTimeout> | undefined;
      constructor(element: Element, private readonly options?: { delay?: number }) {
        this.element = element;
        if (!made.has(element)) made.set(element, this);
      }
      show(): void {
        if (!this.element) throw new TypeError(DISPOSED);
        const text = kind === '알림' ? this.element.textContent?.replace(/\s+/g, ' ').trim() : '';
        log.push([kind, this.element.id, text, this.element.className, this.options ?? null]);
        if (kind !== '알림') return;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => { this.hide(); }, this.options?.delay ?? 5000);
      }
      hide(): void { log.push([`${kind} 닫기`, this.element?.id]); }
      dispose(): void {
        clearTimeout(this.timer);
        if (this.element) made.delete(this.element);
        this.element = null;
      }
    };
  };
  return { Toast: shown('알림'), Modal: shown('창') };
}

/** 셸은 본문을 갈아 끼우기 전에 그 안의 창과 알림 띠를 버린다(`disposeBootstrapInstances`). */
function disposeIn(nodes: ChildNode[]): void {
  const kinds = Object.values(Reflect.get(globalThis, 'bootstrap') as Record<string, { getInstance?(element: Element): Piece | null }>);
  for (const node of nodes) {
    if (!(node instanceof Element)) continue;
    for (const element of [node, ...node.querySelectorAll('.modal, .toast')]) {
      for (const kind of kinds) kind.getInstance?.(element)?.dispose?.();
    }
  }
}

function fakeBrowser({ confirms = [], wide = true, hidden = false, reason = '', tools }: Options, log: unknown[]): void {
  const left = [...confirms];
  vi.stubGlobal('confirm', (text: string) => {
    const answer = left.shift() ?? true;
    log.push(['확인', text, answer]);
    return answer;
  });
  vi.stubGlobal('alert', (text: string) => { log.push(['경고', text]); });
  vi.stubGlobal('prompt', (text: string) => { log.push(['묻기', text]); return reason; });
  vi.stubGlobal('open', (...address: unknown[]) => { log.push(['새 창', ...address]); });
  vi.stubGlobal('bootstrap', fakeBootstrap(log));
  vi.stubGlobal('matchMedia', (media: string) => ({
    media, matches: media.includes('pointer') || wide, addEventListener: () => undefined, addListener: () => undefined, removeEventListener: () => undefined,
  }));
  Element.prototype.scrollIntoView = function scroll(this: Element, options) { log.push(['보이게 옮김', this.id || this.className, options]); };
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', { configurable: true, get: () => (hidden ? null : document.body) });
  vi.spyOn(window.location, 'href', 'set').mockImplementation((address) => { log.push(['주소 옮김', address]); });
  const note = (what: string, detail?: unknown): void => { log.push([what, detail]); };
  for (const [name, tool] of Object.entries(tools?.(note) ?? {})) vi.stubGlobal(name, tool);
}

async function settle(): Promise<void> {
  for (let turn = 0; turn < 6; turn += 1) await nextTurn();
}

function found(selector: string): HTMLElement {
  const element = document.querySelector<HTMLElement>(selector);
  if (!element) throw new Error(`화면에 없는 자리입니다: ${selector}`);
  return element;
}

/** 본문을 갈아 끼우는 함수를 만든다. 처음 있던 것이 본문이고, 나중에 body 에 붙은 것은 창이다. */
function swapper(start: () => Promise<void>): (html: string) => Promise<void> {
  let main = [...document.body.childNodes];
  return async (html) => {
    const next = document.createElement('template');
    next.innerHTML = html;
    const nodes = [...next.content.childNodes];
    disposeIn(main);
    main.forEach((node) => { node.remove(); });
    document.body.prepend(...nodes);
    main = nodes;
    if (document.querySelector('.erp-as-dashboard')) await start();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    await settle();
  };
}

function stageOf(log: unknown[], screens: string[], swap: Stage['swap']): Stage {
  const send = async (selector: string, event: Event): Promise<boolean> => {
    const passed = found(selector).dispatchEvent(event);
    await settle();
    return passed;
  };
  return {
    settle,
    send,
    swap,
    log: () => log,
    keep: () => { screens.push(snapshot()); },
    pass: async (ms) => { await vi.advanceTimersByTimeAsync(ms); await settle(); },
    press: async (selector) => { found(selector).click(); await settle(); },
    put: async (selector, value, ...events) => {
      (found(selector) as HTMLInputElement).value = value;
      for (const name of events) await send(selector, new Event(name, { bubbles: name !== 'blur' }));
    },
    key: async (selector, name, more = {}) => {
      await send(selector, new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true, ...more }));
    },
  };
}

const runFile = (path: string): void => { new Function(readFileSync(path, 'utf8').replace(/\r\n/g, '\n'))(); };

/** 옛 화면처럼 `scripts` 는 처음 한 번만, AS 화면 스크립트는 화면이 바뀔 때마다 돌린다. */
function oldStarter(scripts: string[] = []): () => Promise<void> {
  const waiting = [...scripts];
  return async () => {
    waiting.splice(0).forEach(runFile);
    new Function(OLD_SCRIPT)();
  };
}

async function startNew(): Promise<void> {
  for (const element of coveredIn(document)) {
    if (element.style.display === 'none') { element.style.display = ''; element.hidden = true; }
  }
  vi.resetModules();
  await import('../../../frontend/as_board/main');
}

function clear(): void {
  for (const name of Object.getOwnPropertyNames(window)) if (LEFT_NAMES.test(name)) Reflect.deleteProperty(window, name);
  localStorage.clear();
  sessionStorage.clear();
  document.cookie = 'foms_as_timeline_hint_dismissed=; max-age=0; path=/';
  document.body.innerHTML = '';
}

/** 화면을 떠난다. 새 스크립트가 남긴 이벤트의 이름을 돌려준다. */
async function leave(listeners: ReturnType<typeof watchListeners>): Promise<string[]> {
  document.body.innerHTML = '';
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  await settle();
  const left = listeners.left();
  listeners.dropAll();
  return left;
}

type StopListener = (reason: unknown, promise: Promise<unknown>) => void;
interface StopWatcher {
  listeners(name: 'unhandledRejection'): StopListener[];
  on(name: 'unhandledRejection', listener: StopListener): void;
  off(name: 'unhandledRejection', listener: StopListener): void;
}

const DISPOSED = '버린 것을 띄웠습니다';

/**
 * 떠난 뒤에 끝난 저장은 옛 화면에서도 버린 알림 띠를 띄우다 멈춘다. 그 멈춤을 일어난 일로 적어 옛것과 견준다.
 * 다른 까닭으로 멈춘 것은 시험 도구에 그대로 넘겨 빨갛게 한다.
 */
function noteStops(log: unknown[]): () => void {
  const node = Reflect.get(globalThis, 'process') as StopWatcher;
  const before = [...node.listeners('unhandledRejection')];
  const note: StopListener = (reason, promise) => {
    if (reason instanceof TypeError && reason.message === DISPOSED) log.push(['멈춤', DISPOSED]);
    else before.forEach((listener) => { listener(reason, promise); });
  };
  before.forEach((listener) => { node.off('unhandledRejection', listener); });
  node.on('unhandledRejection', note);
  return () => {
    node.off('unhandledRejection', note);
    before.forEach((listener) => { node.on('unhandledRejection', listener); });
  };
}

type Act = (stage: Stage) => Promise<void> | void;

async function play(start: () => Promise<void>, act: Act, options: Options): Promise<Seen & { left: string[] }> {
  clear();
  vi.useFakeTimers({ toFake: [...TICKING], now: NOW });
  const log: unknown[] = [];
  const screens: string[] = [];
  const missing: string[] = [];
  window.history.replaceState(null, '', `/erp/as${options.query ?? ''}`);
  document.body.innerHTML = options.html;
  const listeners = watchListeners();
  const heardAll = noteStops(log);
  fakeServer(options.answers ?? {}, log, missing);
  fakeBrowser(options, log);
  options.before?.();
  const swap = swapper(start);
  await start();
  await settle();
  const stage = stageOf(log, screens, swap);
  await act(stage);
  await settle();
  stage.keep();
  const left = await leave(listeners);
  heardAll();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  expect(missing, '답을 정하지 않은 요청이 있습니다').toEqual([]);
  return { log, screens, left };
}

/** 옛것과 새것에 같은 일을 시켜 화면과 일어난 일이 같은지 본다. 새것이 남긴 이벤트는 `leftOver` 와 같아야 한다. */
export async function expectSame(options: Options, act: Act = () => undefined): Promise<Seen> {
  const old = await play(oldStarter(options.scripts), act, options);
  const fresh = await play(startNew, act, options);
  expect(fresh.log).toEqual(old.log);
  const shown = (screens: string[]): string[] => (options.looseGaps ? screens.map((one) => one.replace(/\s*(<[^>]*>)\s*/g, '$1\n')) : screens);
  expect(shown(fresh.screens)).toEqual(shown(old.screens));
  expect(fresh.left, '화면을 떠난 뒤 남은 이벤트').toEqual(options.leftOver ?? []);
  return { log: old.log, screens: old.screens };
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  document.body.innerHTML = '';
});
