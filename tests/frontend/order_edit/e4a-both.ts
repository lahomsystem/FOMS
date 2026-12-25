/** 저절로 저장하기를 옛 스크립트와 새 코드로 차례로 돌려 견주는 도우미. 주문서의 나머지 일은 둘 다 새 코드가 맡는다. */
import { expect, vi } from 'vitest';
import oldScript from '../../../static/js/orders/erp-order-autosave.js?raw';
import stageScript from '../../../static/js/orders/erp-stage-override.js?raw';
import { nextTurn } from '../support/turn';
import { clean } from './old-shared';

type Json = Record<string, unknown>;
export interface Work { ts: number; payload: { draft_token: string; [key: string]: unknown }; [key: string]: unknown }
interface Draft extends Json { order_id: number; draft_token: string; updated_at_ms: number; mutation_version: number }
export interface Autosave {
  clearLocal: () => void; saveServer: () => Promise<unknown>; start: () => void; isDirty: () => boolean;
  hasUnsavedEdits: () => boolean; recaptureBaseline: () => void; followRecordVersion: (from: number, to: number) => void;
}
/** 여는 화면. order 가 0 이면 새 주문이다. enabled 는 주문서를 쓰는 화면인지, draft 는 새 주문인지를 따로 정할 때 준다. */
export interface Opening { order: number; html?: string; loaded?: boolean; enabled?: boolean; draft?: boolean }

const LOCAL = 'foms:erp-add-autosave:v1';
export const KEY = { add: `${LOCAL}:u7`, edit: `${LOCAL}:edit:u7:o31`, legacy: LOCAL };
export const FORM = `<div class="card" data-erp-order-id="0"><div id="erp-order-config" data-current-user-id="7"></div>
  <div id="erp-restore-banner" style="display: none"><span id="erp-restore-time"></span><button id="erp-restore-resume"></button><button id="erp-restore-discard"></button></div>
  <span id="erp-autosave-indicator" class="d-none"></span><button id="erp-order-tab"></button>
  <div id="erp-order"><input id="erp-customer-name"><input id="erp-customer-phone"><input id="erp-manager"><input id="erp-construction-workers">
    <select id="erp-workflow-stage"><option value=""></option><option value="RECEIVED"></option><option value="MEASURE"></option><option value="DRAWING"></option></select>
    <select id="erp-orderer-select"><option value=""></option></select><input type="checkbox" id="erp-orderer-direct"><input id="erp-orderer">
    <input type="checkbox" id="erp-urgent-flag"><input id="erp-urgent-reason"><input type="checkbox" id="erp-self-measurement"><input type="checkbox" id="erp-regional-order">
    <input id="erp-regional-construction-type"><input id="erp-partner-load-date"><input id="erp-received-date"><input id="erp-received-time">
    <input id="erp-address"><input id="erp-address-note"><input id="erp-measurement-date"><input id="erp-measurement-time"><select id="erp-measurement-time-select"><option value=""></option></select>
    <input id="erp-measurement-note"><input id="erp-construction-date"><input id="erp-construction-time"><select id="erp-construction-time-select"><option value=""></option></select>
    <input id="erp-construction-note"><input id="erp-phone-note"><input id="erp-deposit-amount"><input id="erp-discount-amount"><input id="erp-free-input-text"><input id="erp-free-input-amount">
    <input id="erp-cash-receipt"><input id="erp-balance-note"><button class="erp-payment-confirm-btn" data-payment-type="deposit"><i id="mark"></i></button>
    <textarea id="erp-notes"></textarea><div id="erp-items"></div></div></div>`;

/** 가짜 서버. 연결을 끊거나(online) 늦게 답하게(slow) 하거나 거절하게(refuse) 할 수 있다. */
class Server {
  online = true;
  refuse = false;
  slow = 0;
  next = 501;
  version = 1;
  draft: Draft | null = null;
  orders: Record<number, Json> = {
    31: { mutation_version: 5, notes: '저장된 메모', structured_data: { parties: { customer: { name: '홍길동', phone: '' } }, workflow: { stage: 'RECEIVED' } } },
    32: { mutation_version: 9, notes: '', structured_data: { parties: { customer: { name: '이영희', phone: '' } }, workflow: { stage: 'MEASURE' } } },
  };

  private save(body: Json): Json {
    const same = this.draft && (body.order_id === this.draft.order_id || body.draft_token === this.draft.draft_token);
    const order_id = same && this.draft ? this.draft.order_id : this.next++;
    this.version += 1;
    this.draft = { ...body, order_id, draft_token: String(body.draft_token), has_content: true, updated_at_ms: Date.now(), mutation_version: this.version };
    return { success: true, order_id, mutation_version: this.version };
  }

  answer(url: string, options?: RequestInit): Json {
    if (this.refuse) return { success: false, message: '거절' };
    if (url.endsWith('/autosave')) return this.save(JSON.parse(String(options?.body)));
    if (url.endsWith('/discard')) this.draft = null;
    if (url.includes('/draft?')) return { success: true, draft: this.draft };
    const id = Number(/orders\/(\d+)\/structured/.exec(url)?.[1]);
    if (!id) return { success: true, attachments: [] };
    if (id !== this.draft?.order_id) return { success: true, ...structuredClone(this.orders[id]) };
    return { success: true, ...this.draft, structured_data: { ...(this.draft.structured_data as object), meta: { draft: true } } };
  }
}

export interface Desk {
  server: Server;
  autosave: Autosave;
  /** 지금 화면 · 브라우저에 적힌 것 · 보낸 것을 찍는다. */
  shot: () => void;
  /** 칸에 글을 쓴다. */
  type: (selector: string, value: string) => void;
  /** 시계를 돌린다. */
  wait: (ms: number) => Promise<void>;
  /** 다른 화면으로 갈아 끼운다. 시작 파일은 처음 돈 묶음을 이어 쓴다. */
  go: (to: Opening) => Promise<void>;
  /** 새로 고친다. 브라우저에 적힌 것과 서버만 남는다. */
  reload: (to: Opening) => Promise<void>;
}

/** 옛 스크립트나 새 코드가 window 에 걸어 둔 값을 읽는다. */
const onPage = (name: string): unknown => Reflect.get(window, name);
const sent: unknown[] = [];
let undo: (() => void)[] = [];

export const el = (selector: string) => document.querySelector<HTMLInputElement>(selector)!;
export const press = (selector: string) => { el(selector).click(); };
export const tell = (name: string, on: EventTarget = document) => { on.dispatchEvent(new Event(name)); };
export const hide = (state: 'hidden' | 'visible') => {
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: state });
  tell('visibilitychange');
};
export const kept = <T = Json>(key: string): T | null => JSON.parse(localStorage.getItem(key) || 'null');

/** 새로 고칠 때 떼려고 window 와 document 에 묶는 듣기를 적어 둔다. */
function watchListeners(): void {
  for (const target of [window, document]) {
    const own = target.addEventListener;
    target.addEventListener = (name: string, heard: EventListenerOrEventListenerObject, options?: boolean | AddEventListenerOptions) => {
      undo.push(() => { target.removeEventListener(name, heard, options); });
      own.call(target, name, heard, options);
    };
    undo.push(() => { target.addEventListener = own; });
  }
}

function leave(): void {
  for (const one of undo.reverse()) one();
  undo = [];
  vi.clearAllTimers();
}

function draw({ order, html = FORM }: Opening): void {
  document.body.innerHTML = html;
  document.querySelector('.card')?.setAttribute('data-erp-order-id', String(order));
}

function fakeServer(server: Server): void {
  const fetch = async (url: string, options?: RequestInit) => {
    sent.push([url, options ?? null]);
    const given = server.online ? server.answer(url, options) : null;
    if (server.slow) await new Promise((resolve) => { setTimeout(resolve, server.slow); });
    if (!given) throw new TypeError('끊김');
    return new Response(JSON.stringify(given));
  };
  Object.assign(window, { fetch });
  Object.defineProperty(navigator, 'sendBeacon', { configurable: true, value: (url: string, body: Blob) => {
    const row: unknown[] = ['띄워 보냄', url, body.type];
    sent.push(row);
    body.text().then((text) => { row.push(text); });
    return true;
  } });
}

let visits = 0;

/** 화면을 처음 연다. 주문서의 나머지 일을 하는 새 코드를 window 에 걸고, 저절로 저장하기만 옛것이나 새것으로 돌린다. */
async function open(kind: 'old' | 'new', server: Server, to: Opening): Promise<() => void> {
  leave();
  clean();
  draw(to);
  watchListeners();
  fakeServer(server);
  visits += 1;
  const visit = visits;
  let words = 0;
  vi.spyOn(crypto, 'randomUUID').mockImplementation(() => `표식-${visit}-${++words}` as ReturnType<Crypto['randomUUID']>);
  Object.assign(window, { ORDER_ID: to.order, ERP_ORDER_ENABLED: to.enabled ?? true, __ERP_ORDER_DRAFT_MODE: to.draft ?? !to.order, fomsCsrfToken: () => 'csrf', confirm: () => true });
  vi.resetModules();
  const { offerOrderEditNames } = await import('../../../frontend/order_edit/shared/global-names');
  offerOrderEditNames();
  new Function(stageScript)();
  const run = kind === 'old'
    ? () => { new Function(oldScript.replace(/\r\n/g, '\n'))(); }
    : (await import('../../../frontend/order_edit/autosave/start')).startOrderAutosave;
  await fill(to, run);
  return run;
}

async function fill(to: Opening, run: () => void): Promise<void> {
  run();
  if (to.order && to.loaded !== false) await (onPage('erpLoadStructured') as () => Promise<void>)();
  await vi.advanceTimersByTimeAsync(200);
}

function look(server: Server) {
  const autosave = onPage('fomsErpAutosave') as Autosave;
  return {
    html: document.body.innerHTML,
    cells: [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')].map((cell) => [cell.id || cell.dataset.erp, cell.value, cell.checked]),
    kept: Object.fromEntries(Array.from({ length: localStorage.length }, (_, at) => localStorage.key(at)!).sort().map((key) => [key, localStorage.getItem(key)])),
    order: [onPage('ORDER_ID'), onPage('__erpLastMutationVersion'), onPage('__ERP_DRAFT_REQUEST_TOKEN')],
    copy: structuredClone(onPage('__erpLastStructuredData')),
    dirty: [autosave.isDirty(), autosave.hasUnsavedEdits()],
    names: Object.keys(autosave),
    server: structuredClone(server.draft),
    sent: structuredClone(sent),
  };
}
export type Shot = ReturnType<typeof look>;

async function run(kind: 'old' | 'new', to: Opening, step: (desk: Desk) => unknown, before?: (server: Server) => void) {
  vi.useFakeTimers({ now: new Date(2026, 2, 5, 9, 20, 7), toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  localStorage.clear();
  sent.length = 0;
  visits = 0;
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
  const server = new Server();
  before?.(server);
  let start = await open(kind, server, to);
  const shots: Shot[] = [];
  const desk: Desk = {
    server,
    get autosave() { return onPage('fomsErpAutosave') as Autosave; },
    shot: () => { shots.push(look(server)); },
    type: (selector, value) => {
      el(selector).value = value;
      el(selector).dispatchEvent(new Event('input', { bubbles: true }));
    },
    wait: async (ms) => { await vi.advanceTimersByTimeAsync(ms); await nextTurn(); },
    go: async (next) => {
      draw(next);
      Object.assign(window, { ORDER_ID: next.order, __ERP_ORDER_DRAFT_MODE: !next.order });
      await fill(next, start);
    },
    reload: async (next) => { start = await open(kind, server, next); },
  };
  desk.shot();
  const result = await step(desk);
  await desk.wait(0);
  desk.shot();
  leave();
  vi.useRealTimers();
  vi.restoreAllMocks();
  return { result, shots };
}

/** 옛것과 새것에 같은 일을 시켜 찍은 것이 모두 같은지 보고, 새것의 결과를 준다. */
export async function same(to: Opening, step: (desk: Desk) => unknown, before?: (server: Server) => void) {
  const old = await run('old', to, step, before);
  const fresh = await run('new', to, step, before);
  expect(fresh).toEqual(old);
  return { ...fresh, last: fresh.shots.slice(-1)[0]! };
}

interface SentDraft extends Json { structured_data: { parties: { customer: { name: string } } } }

/** 서버에 저절로 저장하려고 보낸 글. */
export const saves = (shot: Shot): SentDraft[] => (shot.sent as [string, RequestInit][])
  .filter(([url]) => url.endsWith('/autosave')).map(([, options]) => JSON.parse(String(options.body)));
