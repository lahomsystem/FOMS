/**
 * 옛 작업대 스크립트와 새 스크립트를 같은 화면에서 똑같이 눌러 보고 견준다.
 * 보낸 요청 · 뜬 창 · 바뀐 화면 · 주소를 차례대로 적어 두 쪽이 같은지 본다. 이름과 번호는 모두 지어낸 것이다.
 */

import { expect, vi } from 'vitest';
import oldText from '../../../static/js/admin/naver-workbench.js?raw';
import { nextTurn } from '../support/turn';

/** 서버 답 하나. 글이면 HTML, `cut` 이면 끊긴 것, `status` 가 있으면 그 번호로 답한다. */
export type Reply = string | 'cut' | { status?: number; body?: unknown; html?: string; type?: string };

export interface Setup {
  /** `.naver-workbench` 안에 들어갈 HTML. */
  html: string;
  /** 뿌리에 붙일 속성. */
  root?: string;
  /** 뿌리 바깥(띠나 셸)에 둘 HTML. */
  outside?: string;
  url?: string;
  isPhone?: boolean;
  /** "POST /주소" 마다 답. 여럿이면 차례로 주고 마지막 것을 되풀이한다. */
  answers?: Record<string, Reply | Reply[]>;
  /** 물음 창에서 누를 것. 적지 않으면 '확인'이다. */
  confirms?: boolean[];
  prompts?: (string | null)[];
  storage?: Record<string, string>;
  /** 자리를 재면 돌려줄 값. 앞에서부터 처음 맞는 것을 쓴다. */
  rects?: [string, { top?: number; bottom?: number; left?: number; right?: number; height?: number }][];
  /** 뒤로가기 기록에 미리 심을 것. */
  state?: unknown;
}

export interface Side {
  click(selector: string, init?: MouseEventInit): Promise<void>;
  /** 칸에 적고 알린다. */
  fill(selector: string, value: string, event?: 'input' | 'change'): Promise<void>;
  check(selector: string, on: boolean): Promise<void>;
  key(selector: string, key: string, init?: KeyboardEventInit): Promise<void>;
  fire(selector: string, name: string, init?: EventInit): Promise<void>;
  /** 시계를 돌린다. */
  wait(ms: number): Promise<void>;
  /** 화면을 적는다. */
  snap(name: string): void;
  /** 너비가 바뀐다. */
  width(isPhone: boolean): Promise<void>;
  /** 창에서 일어난 일. */
  fireWindow(name: string): Promise<void>;
  /** 뒤로가기. */
  back(state: unknown, url: string): Promise<void>;
  log: string[];
}

type Listener = [EventTarget, string, EventListenerOrEventListenerObject | null, boolean | AddEventListenerOptions | undefined];

type WidthRun = (event: { matches: boolean }) => void;

const ORIGIN = 'https://foms.test';

function answerOf(reply: Reply): Response {
  if (reply === 'cut') throw new TypeError('Failed to fetch');
  if (typeof reply === 'string') return new Response(reply, { headers: { 'Content-Type': 'text/html' } });
  if (reply.html !== undefined) return new Response(reply.html, { status: reply.status ?? 200, headers: { 'Content-Type': reply.type ?? 'text/html' } });
  return new Response(JSON.stringify(reply.body), { status: reply.status ?? 200, headers: { 'Content-Type': 'application/json' } });
}

function fakeFetch(setup: Setup, log: string[]) {
  const asked: Record<string, number> = {};
  return async (input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> => {
    const url = new URL(String(input), ORIGIN);
    const route = `${init.method ?? 'GET'} ${url.pathname}`;
    log.push(`요청 ${route}${url.search} ${typeof init.body === 'string' ? sorted(init.body) : ''} ${JSON.stringify(init.headers ?? {})}`);
    const known = setup.answers?.[route];
    if (known === undefined) throw new Error(`답을 정하지 않은 요청: ${route}`);
    const list = Array.isArray(known) ? known : [known];
    const at = asked[route] ?? 0;
    asked[route] = at + 1;
    return answerOf(list[Math.min(at, list.length - 1)] as Reply);
  };
}

/** 칸 차례는 뜻이 없으므로 이름 차례로 적는다. */
function sorted(body: string): string {
  const value = JSON.parse(body) as Record<string, unknown>;
  return JSON.stringify(Object.fromEntries(Object.entries(value).sort(([a], [b]) => (a < b ? -1 : 1))));
}

function fakeLocation(log: string[]): Location {
  const real = window.location;
  return new Proxy(real, {
    get(target, name) {
      if (name === 'reload') return () => { log.push('새로고침'); };
      if (name === 'assign' || name === 'replace') return (href: string) => { log.push(`이동 ${href}`); };
      const value = Reflect.get(target, name, target) as unknown;
      return typeof value === 'function' ? value.bind(target) : value;
    },
    set(_target, name, value) {
      log.push(`이동 ${String(name)} ${String(value)}`);
      return true;
    },
  });
}

/** 부트스트랩 창 흉내. 열고 닫을 때 진짜처럼 알린다. */
function fakeModal(log: string[]) {
  const made = new Map<Element, unknown>();
  const create = (element: Element) => {
    const modal = {
      show() { log.push(`창 열기 ${element.id}`); element.classList.add('show'); element.dispatchEvent(new Event('show.bs.modal', { bubbles: true })); },
      hide() { log.push(`창 닫기 ${element.id}`); element.classList.remove('show'); element.dispatchEvent(new Event('hidden.bs.modal', { bubbles: true })); },
      dispose() { log.push(`창 버리기 ${element.id}`); made.delete(element); },
    };
    made.set(element, modal);
    return modal;
  };
  return {
    getInstance: (element: Element) => made.get(element) ?? null,
    getOrCreateInstance: (element: Element) => made.get(element) ?? create(element),
  };
}

/** 자리를 재고 옮기는 일. 시험 화면에는 자리가 없어 정해 준 값을 돌려준다. */
function stubPlaces(setup: Setup, log: string[]): void {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: Element) {
    const known = setup.rects?.find(([selector]) => this.matches(selector))?.[1];
    return { top: 0, bottom: 0, left: 0, right: 0, width: 0, height: 0, x: 0, y: 0, ...known, toJSON: () => '' } as DOMRect;
  });
  Element.prototype.scrollIntoView = function scroll(this: Element, how?: unknown) { log.push(`부르기 ${this.id}${this.getAttribute('data-link-id') ?? ''} ${JSON.stringify(how)}`); };
}

function stubs(setup: Setup, log: string[], widths: WidthRun[]): void {
  const confirms = [...(setup.confirms ?? [])];
  const prompts = [...(setup.prompts ?? [])];
  vi.stubGlobal('fetch', fakeFetch(setup, log));
  vi.stubGlobal('alert', (text: string) => { log.push(`알림 ${text}`); });
  vi.stubGlobal('confirm', (text: string) => { log.push(`물음 ${text}`); return confirms.length ? confirms.shift() : true; });
  vi.stubGlobal('prompt', (text: string, first: string) => { log.push(`적기 ${text} [${first}]`); return prompts.length ? prompts.shift() : ''; });
  vi.stubGlobal('open', (...args: unknown[]) => { log.push(`새 탭 ${args.join(' ')}`); return null; });
  vi.stubGlobal('scrollTo', (...args: unknown[]) => { log.push(`화면 옮기기 ${JSON.stringify(args)}`); });
  vi.stubGlobal('bootstrap', { Modal: fakeModal(log) });
  vi.stubGlobal('location', fakeLocation(log));
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: Boolean(setup.isPhone) && query.includes('max-width'), media: query, addEventListener: (_name: string, run: WidthRun) => { widths.push(run); } }));
  stubPlaces(setup, log);
  vi.stubGlobal('requestAnimationFrame', (done: FrameRequestCallback) => window.setTimeout(() => done(0), 16));
}

/** 문서와 창에 붙인 듣기를 적어 두었다가 끝날 때 뗀다. */
function trackListeners(): () => void {
  const added: Listener[] = [];
  const spies = [document, window].map((target) => {
    const real = target.addEventListener.bind(target);
    return vi.spyOn(target, 'addEventListener').mockImplementation((name: string, run: EventListenerOrEventListenerObject | null, options?: boolean | AddEventListenerOptions) => {
      added.push([target, name, run, options]);
      real(name, run as EventListener, options);
    });
  });
  return () => {
    spies.forEach((spy) => { spy.mockRestore(); });
    added.forEach(([target, name, run, options]) => { target.removeEventListener(name, run as EventListener, options); });
  };
}

/** 칸에 적힌 값과 켠 것은 HTML 글에 나오지 않으므로 따로 적는다. */
function pictureOf(): string {
  const boxes = Array.from(document.querySelectorAll<HTMLInputElement>('input, select, textarea, button, dialog'), (el) =>
    `${el.tagName}#${el.id}.${el.className} ${el.value ?? ''}|${String(el.checked)}|${String(el.disabled)}|${String((el as unknown as HTMLDialogElement).open)}`);
  const html = document.documentElement.outerHTML.replace(/ data-started="true"/g, '');
  return [html, ...boxes, `주소 ${window.location.href}`, `기록 ${JSON.stringify(window.history.state)}`,
    `초점 ${document.activeElement?.id ?? ''} ${document.activeElement?.className ?? ''}`].join('\n');
}

async function settle(): Promise<void> {
  for (let turn = 0; turn < 12; turn += 1) await nextTurn();
}

function handOf(log: string[], widths: WidthRun[]): Side {
  const need = <T extends Element = HTMLInputElement>(selector: string): T => {
    const el = document.querySelector<T>(selector);
    if (!el) throw new Error(`화면에 ${selector} 이 없습니다.`);
    return el;
  };
  const after = async (what: string): Promise<void> => { await settle(); log.push(`── ${what}`, pictureOf()); };
  return {
    log,
    async click(selector, init = {}) {
      const event = new MouseEvent('click', { bubbles: true, cancelable: true, ...init });
      need(selector).dispatchEvent(event);
      log.push(`막음 ${String(event.defaultPrevented)}`);
      await after(`누름 ${selector}`);
    },
    async fill(selector, value, event = 'input') {
      need(selector).value = value;
      need(selector).dispatchEvent(new Event(event, { bubbles: true }));
      await after(`적음 ${selector}`);
    },
    async check(selector, on) {
      need(selector).checked = on;
      need(selector).dispatchEvent(new Event('change', { bubbles: true }));
      await after(`켬 ${selector}`);
    },
    async key(selector, key, init = {}) {
      const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init });
      need(selector).dispatchEvent(event);
      log.push(`막음 ${String(event.defaultPrevented)}`);
      await after(`글쇠 ${selector} ${key}`);
    },
    async fire(selector, name, init = { bubbles: true }) {
      need(selector).dispatchEvent(new Event(name, init));
      await after(`일어남 ${selector} ${name}`);
    },
    async wait(ms) {
      for (let left = ms; left > 0; left -= 500) {
        vi.advanceTimersByTime(Math.min(500, left));
        await settle();
      }
      await after(`${ms}ms 뒤`);
    },
    snap(name) { log.push(`── ${name}`, pictureOf()); },
    async width(isPhone) {
      vi.stubGlobal('matchMedia', () => ({ matches: isPhone }));
      widths.forEach((run) => { run({ matches: isPhone }); });
      await after('너비');
    },
    async fireWindow(name) {
      window.dispatchEvent(new Event(name));
      await after(`창에서 ${name}`);
    },
    async back(state, url) {
      window.history.replaceState(state, '', url);
      window.dispatchEvent(new PopStateEvent('popstate', { state }));
      await after('뒤로가기');
    },
  };
}

async function play(isOld: boolean, setup: Setup, act: (side: Side) => Promise<void>): Promise<string[]> {
  const log: string[] = [];
  vi.useFakeTimers({ now: new Date('2026-09-15T03:00:00Z'), toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date'] });
  // happy-dom 의 `window.location.href` 를 바꾸지 않고 주소만 옮긴다.
  (window as unknown as { happyDOM: { setURL(url: string): void } }).happyDOM.setURL(ORIGIN + (setup.url ?? '/admin/naver-ingest/triage'));
  window.history.replaceState(setup.state ?? null, '', window.location.href);
  document.documentElement.removeAttribute('style');
  document.documentElement.removeAttribute('class');
  document.body.removeAttribute('style');
  document.body.removeAttribute('class');
  document.body.innerHTML = `${setup.outside ?? ''}<div class="naver-workbench" ${setup.root ?? ''}>${setup.html}</div>`;
  localStorage.clear();
  sessionStorage.clear();
  Object.entries(setup.storage ?? {}).forEach(([name, value]) => { localStorage.setItem(name, value); });
  const widths: WidthRun[] = [];
  stubs(setup, log, widths);
  const letGo = trackListeners();
  try {
    if (isOld) new Function(oldText)();
    else {
      vi.resetModules();
      await import('../../../frontend/naver_desk/main');
    }
    await settle();
    log.push('── 처음', pictureOf());
    await act(handOf(log, widths));
    log.push(`적어 둔 것 ${JSON.stringify({ ...localStorage })} ${JSON.stringify({ ...sessionStorage })}`);
  } finally {
    letGo();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.useRealTimers();
    document.body.innerHTML = '';
  }
  return log;
}

/** 두 쪽에서 똑같이 해 보고 같은지 본다. 돌려주는 것은 새 쪽의 기록에서 화면 글을 뺀 것이다. */
export async function same(setup: Setup, act: (side: Side) => Promise<void>): Promise<string[]> {
  const before = await play(true, setup, act);
  const after = await play(false, setup, act);
  expect(after).toEqual(before);
  return after.filter((line) => /^(요청|알림|물음|적기|새 탭|새로고침|이동|창 |부르기)/.test(line));
}
