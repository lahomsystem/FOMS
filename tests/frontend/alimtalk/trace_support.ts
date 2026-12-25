/** 보낸 기록 시험이 함께 쓰는 도우미: 옛 스크립트와 새 스크립트에 같은 일을 시켜, 일어난 일과 화면을 견준다. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const OLD_SCRIPT = read('static/js/orders/erp-alimtalk-trace.js');
const HISTORY_WINDOW = plainHtml(read('templates/alimtalk/trace_modal.html'));
const FLAG = '__FOMS_ALIMTALK_TRACE_BOUND';
const NAMES = ['erpAlimtalkTraceRender', 'erpOpenAlimtalkTracePanel'];

/** 시험 속의 지금. 한국 시각 2026-03-05 10:00 이다. */
export const NOW = Date.parse('2026-03-05T01:00:00Z');
export const EVENTS = '/api/orders/7/events?limit=50&event_type=ALIMTALK_SENT,ALIMTALK_FAILED,SHARE_ALIMTALK,SHARE_SMS,CHANNELTALK_PUSH';
export const CONFIRM = '/api/kakao/alimtalk/confirm-channel/7';

export interface Situation {
  orderId?: unknown;
  /** 태블릿 실측 화면처럼 칩 자리에 적어 둔 주문 번호. */
  slotOrder?: string;
  /** 화면이 받아 둔 주문 내용. */
  data?: unknown;
  /** 이력 창이 있는 화면인지. 태블릿에는 없다. */
  panel?: boolean;
  slots?: boolean;
  bootstrap?: boolean;
  /** 까닭을 글로 바꾸는 함수가 있는지. */
  reasons?: boolean;
  /** 화면을 아직 읽는 중에 스크립트가 도는지. */
  loading?: boolean;
  /** 주소마다 돌려줄 답. 안 적은 주소는 연결이 안 된다. */
  replies?: Record<string, () => unknown>;
}

export interface Page {
  log: unknown[];
  click(selector: string): Promise<void>;
  tell(name: string, detail?: unknown): Promise<void>;
  /** 시계를 돌린다. */
  wait(ms: number): Promise<void>;
  call(name: string): Promise<void>;
  /** 화면이 받아 둔 주문 내용을 갈아 끼운다. */
  setData(data: unknown): void;
}
export type Act = (page: Page) => Promise<unknown>;
export type Run = () => unknown;

const globals = window as unknown as Record<string, unknown>;

async function settle(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

function setGlobals(log: unknown[], now: Situation): void {
  vi.stubGlobal('fetch', async (url: string, options: unknown) => {
    log.push(['요청', Date.now() - NOW, url, options]);
    const reply = now.replies?.[url];
    if (!reply) throw new TypeError('Failed to fetch');
    const body = await reply();
    return { json: async () => { if (body === undefined) throw new SyntaxError('JSON 이 아니다'); return body; } };
  });
  vi.stubGlobal('ORDER_ID', 'orderId' in now ? now.orderId : 7);
  vi.stubGlobal('bootstrap', now.bootstrap === false ? undefined : {
    Modal: { getOrCreateInstance: (el: Element) => ({ show: () => { log.push(['창 열기', el.id]); } }) },
  });
  vi.stubGlobal('erpAlimtalkReasonLabel', now.reasons === false ? undefined : (code: unknown) => `까닭(${String(code)})`);
  // 옛것이 바꾼 값을 새것이 물려받지 않게 늘 사본을 준다.
  globals.__erpLastStructuredData = now.data === undefined ? undefined : JSON.parse(JSON.stringify(now.data));
}

function drawScreen({ slots = true, slotOrder, panel = true }: Situation): void {
  const order = slotOrder === undefined ? '' : ` data-erp-alimtalk-trace-order="${slotOrder}"`;
  document.body.innerHTML = `
    ${slots ? `<div id="wide" data-erp-alimtalk-trace${order}>앞서 있던 글</div><div id="narrow" data-erp-alimtalk-trace="compact"></div>` : ''}
    <button id="open" data-erp-alimtalk-trace-open><i id="icon"></i></button><button id="other"></button>${panel ? HISTORY_WINDOW : ''}`;
}

async function outcome(runs: Run[], now: Situation, act: Act): Promise<{ log: unknown[]; screen: unknown }> {
  const log: unknown[] = [];
  const bound: Array<[string, EventListener]> = [];
  [FLAG, ...NAMES, 'fomsHub'].forEach((name) => { delete globals[name]; });
  vi.useFakeTimers({ now: NOW, toFake: ['Date', 'setTimeout', 'clearTimeout'] });
  drawScreen(now);
  setGlobals(log, now);
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: unknown) => {
    bound.push([type, listener as EventListener]);
    add(type, listener as EventListener);
  });
  if (now.loading) vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
  const onRefresh = (): void => { log.push(['다시 그림 알림', document.getElementById('wide')?.innerHTML]); };
  const onClick = (event: Event): void => { log.push(['누름', (event.target as Element).id, event.defaultPrevented]); };
  add('foms:send-trace-refresh', onRefresh);
  try {
    for (const run of runs) await run();
    add('click', onClick);
    await settle();
    await act({
      log,
      click: async (selector) => { need(document, selector).click(); await settle(); },
      tell: async (name, detail) => { document.dispatchEvent(new CustomEvent(name, { detail })); await settle(); },
      wait: async (ms) => { vi.advanceTimersByTime(ms); await settle(); },
      call: async (name) => { (globals[name] as () => void)(); await settle(); },
      setData: (data) => { globals.__erpLastStructuredData = data; },
    });
    return {
      log,
      screen: {
        html: document.body.innerHTML,
        data: globals.__erpLastStructuredData,
        bound: bound.map(([type]) => type),
        waiting: vi.getTimerCount(),
        names: [globals[FLAG], ...NAMES.map((name) => typeof globals[name])],
      },
    };
  } finally {
    bound.forEach(([type, listener]) => document.removeEventListener(type, listener));
    document.removeEventListener('foms:send-trace-refresh', onRefresh);
    document.removeEventListener('click', onClick);
    delete globals.__erpLastStructuredData;
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  }
}

export const runOld: Run = () => new Function(OLD_SCRIPT)();
export const runNew: Run = async () => {
  vi.resetModules();
  return import('../../../frontend/alimtalk/trace_main');
};

export interface Seen {
  log: unknown[];
  html: string;
}

const seen = ({ log, screen }: { log: unknown[]; screen: unknown }): Seen => ({ log, html: (screen as { html: string }).html });

/** 옛것과 새것에 같은 일을 시켜 같은지 보고, 일어난 일과 마지막 화면을 돌려준다. */
export async function same(now: Situation, act: Act = async () => undefined): Promise<Seen> {
  const old = await outcome([runOld], now, act);
  expect(await outcome([runNew], now, act)).toEqual(old);
  return seen(old);
}

/** 두 스크립트를 차례로 돌려 본다. 배포 순간에 열어 둔 화면에서 생길 수 있다. */
export async function both(runs: Run[], now: Situation, act: Act): Promise<Seen> {
  return seen(await outcome(runs, now, act));
}

/** 적힌 일 가운데 한 가지만 고른다. */
export const picked = (log: unknown[], kind: string): unknown[][] =>
  (log as unknown[][]).filter(([name]) => name === kind).map(([, ...rest]) => rest);
