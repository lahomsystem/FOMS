/** 옛 아래 창과 새 아래 창을 같은 화면에 올리고, 무엇을 할 때마다 화면과 부른 일을 적는다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';

const OLD = readFileSync('static/js/measurement/map-mobile-sheet.js', 'utf8').replace(/\r\n/g, '\n');
// map-mobile.css 와 글자까지 같아야 하는 조건.
const PHONE = '(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))';
const PAGE = `
  <div class="map-left"><div id="map-content"></div><button id="map-button">단추</button><div class="foms-kmap-popup"><p id="popup-text">창</p></div></div>
  <div class="map-right-panel">
    <div class="order-list-header">주문 목록</div>
    <div class="order-list-content" id="order-list-content"><div class="order-item">주문</div></div>
    <div class="order-detail-panel" id="order-detail-panel" style="display: none;"><div class="order-detail-header"><button>닫기</button></div></div>
  </div>`;

export interface Screen {
  phone?: boolean;
  /** 저장해 둔 높이. 'blocked' 면 저장소를 쓸 수 없다. */
  stored?: string;
  /** 처음부터 상세가 열려 있는지. */
  detailShown?: boolean;
  /** 방문 기록을 바꿀 수 없는 브라우저인지. */
  historyBlocked?: boolean;
  /** 화면에서 뺄 조각. */
  without?: string;
}

/** 본문 스크립트와 아래 창이 서로 부르는 함수. */
interface Calls {
  load(orderId: number): unknown;
  close(): void;
  openDetail(orderId: number): void;
}

type Globals = Record<string, unknown>;
const globals = window as unknown as Globals;

/** 본문 스크립트가 하는 일만 남긴 것. */
function fakePage(log: string[], detail: HTMLElement | null, calls: Calls) {
  return {
    loadOrderDetail: async (orderId: number): Promise<void> => {
      log.push(`상세 받기 ${orderId}`);
      if (detail) detail.style.display = 'block';
    },
    closeOrderDetail: (): void => {
      log.push('상세 닫기');
      if (detail) detail.style.display = 'none';
    },
    selectOrder: (orderId: number): void => {
      log.push(`주문 고르기 ${orderId}`);
      calls.load(orderId);
    },
  };
}

function runOld(page: ReturnType<typeof fakePage>, calls: Calls, leaving: AbortSignal): void {
  Reflect.deleteProperty(globals, '__FOMS_MAP_MOBILE_BOUND');
  Reflect.deleteProperty(globals, 'FomsMapMobileSheet');
  Object.assign(globals, page);
  // 옛 스크립트는 문서에 단 것을 거두지 않아 다음 시험까지 남는다. 여기서만 거둘 수 있게 달아 준다.
  const spies = [document, window].map((place) => {
    const add = place.addEventListener.bind(place) as EventTarget['addEventListener'];
    return vi.spyOn(place as EventTarget, 'addEventListener').mockImplementation((type, listener, options) => {
      add(type, listener, { ...(options as AddEventListenerOptions), signal: leaving });
    });
  });
  (0, eval)(OLD);
  for (const spy of spies) spy.mockRestore();
  calls.load = (orderId) => (globals['loadOrderDetail'] as Calls['load'])(orderId);
  calls.close = () => { (globals['closeOrderDetail'] as Calls['close'])(); };
  const sheet = globals['FomsMapMobileSheet'] as Pick<Calls, 'openDetail'> | undefined;
  calls.openDetail = sheet?.openDetail ?? page.selectOrder;
}

async function runNew(page: ReturnType<typeof fakePage>, calls: Calls, leaving: AbortSignal): Promise<void> {
  vi.resetModules();
  const detail = await import('../../../../frontend/site_map/phone-sheet/detail');
  const sheet = await import('../../../../frontend/site_map/phone-sheet/sheet');
  sheet.startPhoneSheet(page, leaving);
  Object.assign(calls, { load: detail.loadOrderDetail, close: detail.closeOrderDetail, openDetail: sheet.openDetail });
}

function fakeStorage(stored: string | undefined, log: string[]) {
  const blocked = (): never => { throw new Error('막힘'); };
  if (stored === 'blocked') return { getItem: blocked, setItem: blocked };
  return {
    getItem: (key: string) => { log.push(`높이 읽기 ${key}`); return stored ?? null; },
    setItem: (key: string, value: string) => { log.push(`높이 저장 ${key}=${value}`); },
  };
}

function fakeHistory(blocked: boolean | undefined, log: string[]) {
  return {
    pushState: (state: unknown) => {
      if (blocked) throw new Error('막힘');
      log.push(`기록 넣기 ${JSON.stringify(state)}`);
    },
    back: () => {
      log.push('뒤로');
      window.dispatchEvent(new Event('popstate'));
    },
  };
}

type Finger = Partial<PointerEventInit>;

/** 화면에서 할 수 있는 일. */
function hands(calls: Calls, screen: EventTarget & { matches: boolean }, list: HTMLElement | null, clock: { now: number }) {
  const at = (target: string): Element => document.querySelector(target) as Element;
  const point = (type: string, target: EventTarget, y: number, more: Finger = {}): void => {
    target.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: 1, clientY: y, clientX: 100, ...more }));
  };
  return {
    open: (orderId: number) => { calls.load(orderId); },
    close: () => { calls.close(); },
    openFromPin: (orderId: number) => { calls.openDetail(orderId); },
    down: (target: string, y: number, more?: Finger) => { point('pointerdown', at(target), y, more); },
    move: (y: number, more?: Finger) => { point('pointermove', document, y, more); },
    up: (y = 0, more?: Finger) => { point('pointerup', document, y, more); },
    cancel: () => { point('pointercancel', document, 0); },
    upOn: (target: string, y: number, more?: Finger) => { point('pointerup', at(target), y, more); },
    click: (target: string) => { at(target).dispatchEvent(new MouseEvent('click', { bubbles: true })); },
    key: (key: string, target?: string) => { (target ? at(target) : document).dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true })); },
    back: () => { window.dispatchEvent(new Event('popstate')); },
    wait: (ms: number) => { clock.now += ms; },
    scrollList: (top: number) => { if (list) list.scrollTop = top; },
    resize: (phone: boolean) => { screen.matches = phone; screen.dispatchEvent(new Event('change')); },
  };
}

export type Hands = ReturnType<typeof hands>;
export type Step = (hand: Hands) => void;

/** 한 걸음마다 남긴 것. */
export interface Seen {
  body: string;
  bodyClass: string;
  focused: string;
  log: string[];
}

async function run(which: 'old' | 'new', screen: Screen, steps: Step[]): Promise<Seen[]> {
  const leaving = new AbortController();
  const log: string[] = [];
  const clock = { now: 1_000_000 };
  document.body.innerHTML = PAGE;
  document.body.className = '';
  if (screen.without) document.querySelector(screen.without)?.remove();
  const sheet = document.querySelector('.map-right-panel');
  if (sheet) Object.defineProperty(sheet, 'offsetHeight', { value: 700 });
  const detail = document.getElementById('order-detail-panel');
  if (detail && screen.detailShown) detail.style.display = 'block';
  const media = Object.assign(new EventTarget(), { matches: screen.phone ?? true });
  vi.stubGlobal('matchMedia', (query: string) => (query === PHONE ? media : null));
  vi.stubGlobal('localStorage', fakeStorage(screen.stored, log));
  vi.stubGlobal('history', fakeHistory(screen.historyBlocked, log));
  vi.stubGlobal('innerHeight', 800);
  vi.spyOn(Date, 'now').mockImplementation(() => clock.now);
  vi.spyOn(console, 'debug').mockImplementation((text: string) => { log.push(text); });

  const calls: Calls = { load: () => undefined, close: () => undefined, openDetail: () => undefined };
  // 본문 스크립트는 아래 창보다 먼저 ESC 를 단다.
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (detail && detail.style.display !== 'none') calls.close();
    else log.push('지도 닫기');
  }, { signal: leaving.signal });
  document.addEventListener('pointermove', (e) => { if (e.defaultPrevented) log.push('화면 밀림 막음'); }, { signal: leaving.signal });
  const page = fakePage(log, detail, calls);
  if (which === 'old') runOld(page, calls, leaving.signal);
  else await runNew(page, calls, leaving.signal);

  const look = (): Seen => ({
    body: document.body.innerHTML,
    bodyClass: document.body.className,
    focused: document.activeElement?.textContent ?? '',
    log: log.splice(0),
  });
  const seen = [look()];
  const hand = hands(calls, media, document.getElementById('order-list-content'), clock);
  for (const step of steps) {
    step(hand);
    seen.push(look());
  }
  leaving.abort();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  return seen;
}

/** 옛것과 새것에 같은 일을 시킨다. */
export async function both(screen: Screen, steps: Step[]): Promise<{ old: Seen[]; fresh: Seen[] }> {
  return { old: await run('old', screen, steps), fresh: await run('new', screen, steps) };
}

/** 창이 지금 어느 높이인지. */
export function heightOf(seen: Seen | undefined): string | undefined {
  return seen?.body.match(/fmm-snap-(\w+)/)?.[1];
}
