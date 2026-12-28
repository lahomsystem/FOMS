/** 긴급 호출 창 시험이 함께 쓰는 도우미: 옛 스크립트와 새 스크립트에 같은 일을 시켜, 일어난 일과 화면을 견준다. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const OLD_SCRIPTS = ['urgent-call-order', 'urgent-call'].map((name) => read(`static/js/foms/${name}.js`));
const CALL_WINDOW = plainHtml(read('templates/alerts/urgent_call.html'));
const NAMES = ['fomsUrgentOrder', 'fomsUrgentCall'];
const FLAG = '__FOMS_URGENT_CALL_BOUND';
const globals = window as unknown as Record<string, unknown>;

export const TARGETS = '/erp/api/urgent-targets';
export const CALL = '/erp/api/urgent-call';
export const search = (query: string): string => `/api/foms/search?group=all&q=${encodeURIComponent(query)}`;

/** 창이 쓰는 자리. */
export const AT = {
  open: '#open',
  send: '[data-foms-urgent-send]',
  message: '[data-foms-urgent-message]',
  error: '[data-foms-urgent-error]',
  count: '[data-foms-urgent-count]',
  people: '[data-foms-urgent-people]',
  addOrder: '[data-foms-urgent-order-add]',
  clearOrder: '[data-foms-urgent-order-clear]',
  orderLabel: '[data-foms-urgent-order-label]',
  picked: '[data-foms-urgent-order-picked]',
  query: '[data-foms-urgent-order-q]',
  results: '[data-foms-urgent-order-results]',
  hit: '[data-foms-urgent-order-hit]',
  person: (id: number): string => `[data-foms-urgent-target="${id}"]`,
  remove: (id: number): string => `[data-foms-urgent-remove="${id}"]`,
  team: (key: string): string => `[data-foms-urgent-team="${key}"]`,
};

export const PEOPLE = [
  { id: 9, name: ' 김철수 ', team: 'ADMIN' },
  { id: 1, name: '홍길동', team: 'SALES' },
  { id: 2, name: '이영희', team: 'SALES' },
  { id: 3, name: '김철수', team: 'CS', selection_team: 'DRAWING' },
  { id: 4, name: null, team: null },
  null,
  { id: '번호 아님', name: '홍길동', team: 'CS' },
];

export interface Reply {
  status?: number;
  /** 서버가 준 내용. 비워 두면 JSON 이 아닌 답이다. */
  body?: unknown;
  /** 답이 오기까지 걸리는 시간. */
  after?: number;
}

export interface Situation {
  /** 창 밖의 화면. */
  page?: string;
  /** 창이 있는 화면인지. */
  modal?: boolean;
  bootstrap?: boolean;
  /** 서버에 적는 도우미가 있는지. */
  writer?: boolean;
  toast?: boolean;
  /** 주소마다 돌려줄 답. 안 적은 주소는 연결이 안 된다. 여럿이면 차례로 쓰고 마지막 것을 되풀이한다. */
  replies?: Record<string, Reply | Reply[]>;
}

export interface Page {
  log: unknown[];
  click(selector: string): Promise<void>;
  type(selector: string, text: string): Promise<void>;
  wait(ms: number): Promise<void>;
  /** 내놓은 이름의 함수를 부른다. */
  call(owner: 'fomsUrgentCall' | 'fomsUrgentOrder', name: string, ...args: unknown[]): Promise<void>;
  note(what: string, selector: string): void;
}
export type Act = (page: Page) => Promise<unknown>;
export type Run = () => unknown;

async function settle(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

function setGlobals(log: unknown[], now: Situation): void {
  const asked: Record<string, number> = {};
  const replies: NonNullable<Situation['replies']> = { [TARGETS]: { body: { success: true, targets: PEOPLE } }, ...now.replies };
  const answer = (from: string) => async (url: string, options: unknown) => {
    log.push([from, Date.now(), url, options]);
    const listed = ([] as Reply[]).concat(replies[url] ?? []);
    const turn = asked[url] ?? 0;
    asked[url] = turn + 1;
    const reply = listed[Math.min(turn, listed.length - 1)];
    if (reply?.after) await new Promise((done) => { setTimeout(done, reply.after); });
    if (!reply) throw new TypeError('Failed to fetch');
    const status = reply.status ?? 200;
    return {
      ok: status < 400,
      status,
      json: async () => { if (reply.body === undefined) throw new SyntaxError('JSON 이 아니다'); return JSON.parse(JSON.stringify(reply.body)); },
    };
  };
  vi.stubGlobal('fetch', answer('요청'));
  vi.stubGlobal('FOMSNotificationWrite', now.writer === false ? undefined : { fetch: answer('적는 요청') });
  vi.stubGlobal('fomsShowToast', now.toast === false ? undefined : (text: string) => { log.push(['알림', text]); });
  vi.stubGlobal('alert', (text: string) => { log.push(['알림 상자', text]); });
  const made = new Map<Element, unknown>();
  const getOrCreateInstance = (el: Element): unknown => {
    if (!made.has(el)) made.set(el, { show: () => { log.push(['창 열기', el.id]); }, hide: () => { log.push(['창 닫기', el.id]); } });
    return made.get(el);
  };
  vi.stubGlobal('bootstrap', now.bootstrap === false ? undefined : {
    Modal: { getOrCreateInstance, getInstance: (el: Element) => made.get(el) ?? null },
  });
}

async function outcome(runs: Run[], now: Situation, act: Act): Promise<{ log: unknown[]; screen: unknown }> {
  const log: unknown[] = [];
  const bound: Array<[string, EventListener]> = [];
  [FLAG, ...NAMES, 'fomsHub'].forEach((name) => { delete globals[name]; });
  vi.useFakeTimers({ now: 0, toFake: ['Date', 'setTimeout', 'clearTimeout'] });
  document.body.innerHTML = `<button id="open" data-foms-urgent-open><i id="icon"></i></button><button id="other"></button>
    ${now.page ?? ''}${now.modal === false ? '' : CALL_WINDOW}`;
  setGlobals(log, now);
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: unknown) => {
    bound.push([type, listener as EventListener]);
    add(type, listener as EventListener);
  });
  const onClick = (event: Event): void => { log.push(['누름', event.defaultPrevented]); };
  try {
    for (const run of runs) await run();
    add('click', onClick);
    await act({
      log,
      click: async (selector) => { need(document, selector).click(); await settle(); },
      type: async (selector, text) => {
        const field = need<HTMLInputElement>(document, selector);
        field.value = text;
        field.dispatchEvent(new Event('input', { bubbles: true }));
        await settle();
      },
      wait: async (ms) => { vi.advanceTimersByTime(ms); await settle(); },
      call: async (owner, name, ...args) => {
        const given = globals[owner] as Record<string, (...values: unknown[]) => unknown>;
        log.push([`${owner}.${name}`, given[name]!(...args)]);
        await settle();
      },
      note: (what, selector) => { log.push([what, need(document, selector).outerHTML]); },
    });
    return {
      log,
      screen: {
        html: document.body.innerHTML,
        message: document.querySelector<HTMLTextAreaElement>(AT.message)?.value,
        query: document.querySelector<HTMLInputElement>(AT.query)?.value,
        focus: document.activeElement?.outerHTML,
        bound: bound.map(([type]) => type),
        waiting: vi.getTimerCount(),
        names: [globals[FLAG], ...NAMES.map((name) => Object.keys((globals[name] ?? {}) as object).sort())],
      },
    };
  } finally {
    bound.forEach(([type, listener]) => document.removeEventListener(type, listener));
    document.removeEventListener('click', onClick);
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  }
}

export const runOld: Run = () => { OLD_SCRIPTS.forEach((script) => { new Function(script)(); }); };
export const runNew: Run = async () => {
  vi.resetModules();
  return import('../../../frontend/alerts/call_main');
};

export interface Seen {
  log: unknown[];
  message: string | undefined;
  /** 자리에 보이는 글. */
  text(selector: string): string;
  /** 자리에 든 것마다 보이는 글. */
  texts(selector: string): string[];
  hidden(selector: string): boolean;
  /** 서버에 보낸 내용 그대로. */
  sent: string[];
}

function seen({ log, screen }: { log: unknown[]; screen: unknown }): Seen {
  const { html, message } = screen as { html: string; message?: string };
  const page = document.createElement('div');
  page.innerHTML = html;
  return {
    log,
    message,
    text: (selector) => need(page, selector).textContent!,
    texts: (selector) => [...page.querySelectorAll(selector)].map((el) => el.textContent!),
    hidden: (selector) => need(page, selector).classList.contains('d-none'),
    sent: picked(log, '적는 요청').map(([, , options]) => (options as { body: string }).body),
  };
}

/** 옛것과 새것에 같은 일을 시켜 같은지 보고, 일어난 일과 마지막 화면을 돌려준다. */
export async function same(now: Situation, act: Act = async () => undefined): Promise<Seen> {
  const old = await outcome([runOld], now, act);
  expect(await outcome([runNew], now, act)).toEqual(old);
  return seen(old);
}

/** 두 스크립트를 차례로 돌려 본다. 배포 순간에 열어 둔 화면에서 생길 수 있다. */
export async function both(runs: Run[], act: Act): Promise<Seen> {
  return seen(await outcome(runs, {}, act));
}

/** 적힌 일 가운데 한 가지만 고른다. */
export const picked = (log: unknown[], kind: string): unknown[][] =>
  (log as unknown[][]).filter(([name]) => name === kind).map(([, ...rest]) => rest);
