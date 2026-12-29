/** 완료 확인 창 시험의 도우미. 옛 스크립트와 새 모듈에 같은 일을 시키고, 화면과 보낸 요청을 견준다. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Server } from '../support/server';
import { nextTurn } from '../support/turn';

const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const SHEET_HTML = plainHtml(read('templates/construction_home/gate/sheet.html'));
const WRITE = read('static/js/foms/foms-write.js');
const HELPERS = ['foms-visit-items', 'foms-cgate-products', 'foms-cgate-thumbs'].map((name) => read(`static/js/construction/${name}.js`));
const OLD_GATE = read('static/js/construction/foms-complete-gate.js');
const OLD_NAMES = ['__FOMS_CGATE_BOUND', 'openCompleteGate', 'FomsVisitItems', 'FomsCgateProducts', 'FomsCgateThumbs', 'fomsMutationFetch', 'fomsUploadOrderAttachmentsBatch', 'fomsShowToast'];

export const NOW = new Date('2026-12-16T09:00:00+09:00');
export const STRUCTURED = 'GET /api/orders/77/structured';
export const ATTACHMENTS = 'POST /api/orders/77/attachments';
export const EVIDENCE = 'POST /api/orders/77/construction/evidence';
export const COMPLETE = 'POST /api/orders/77/construction/complete';
export const VISIT = 'GET /api/orders/77/construction/visit-items';
export const DONE_BUTTON = '[data-foms-cgate-complete]';
export const READY = { after: [1, 2], signature_att_id: 9 };

export const saved = (evidence: object | null) => json({ success: true, structured_data: { construction: { evidence } } });
export const good = (data: unknown = {}) => json({ success: true, data });

/** 공용 올리기가 받은 것과, 시험이 답을 정하는 손잡이. */
export interface Batch {
  options: Record<string, unknown> & { files: File[]; onFileDone(info: unknown): void };
  finish(): void;
  break(error: Error): void;
}

export interface Options {
  /** 창 말고 화면에 더 있는 것(주문 카드와 표). */
  rows?: string;
  setup?: (server: Server) => void;
  /** 공용 저장 스크립트가 아직 실리지 않은 화면. */
  withoutWrite?: boolean;
  withoutUpload?: boolean;
  userAgent?: string;
  /** 서명 그림을 만들지 못하는 기기. */
  noPicture?: boolean;
}

export interface World {
  isNew: boolean;
  root: HTMLElement;
  sheet: HTMLElement;
  server: Server;
  batches: Batch[];
  open(orderId?: string): Promise<void>;
  tap(selector: string): Promise<void>;
  /** 지금 모습을 적어 둔다. */
  keep(): void;
  fire(target: EventTarget, name: string, values?: object): Promise<void>;
  /** 다른 탭으로 갔다가 돌아온다. */
  comeBack(): Promise<void>;
  wait(ms: number): Promise<void>;
}

export type Act = (world: World) => Promise<void>;
type Listener = [string, EventListenerOrEventListenerObject, boolean];

const settle = async (): Promise<void> => { for (let i = 0; i < 25; i += 1) await nextTurn(); };
const runScript = (source: string): void => { new Function(source)(); };
const forget = (): void => { for (const name of OLD_NAMES) Reflect.deleteProperty(window, name); };

/** 문서에 달린 듣기를 센다. 옛 스크립트는 스스로 떼지 않아 시험이 대신 뗀다. */
function watchListeners(): { alive: Listener[]; clear(): void } {
  const alive: Listener[] = [];
  const add = document.addEventListener.bind(document);
  const remove = document.removeEventListener.bind(document);
  const capture = (options: unknown): boolean => (typeof options === 'object' ? Boolean((options as AddEventListenerOptions | null)?.capture) : Boolean(options));
  const same = (left: Listener, right: Listener): boolean => left.every((part, i) => part === right[i]);
  vi.spyOn(document, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject, options?: unknown) => {
    const entry: Listener = [name, listener, capture(options)];
    if (!alive.some((each) => same(each, entry))) alive.push(entry);
    add(name, listener, options as AddEventListenerOptions);
  });
  vi.spyOn(document, 'removeEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject, options?: unknown) => {
    const at = alive.findIndex((each) => same(each, [name, listener, capture(options)]));
    if (at >= 0) alive.splice(at, 1);
    remove(name, listener, options as AddEventListenerOptions);
  });
  return { alive, clear: () => { for (const [name, listener, phase] of alive.splice(0)) remove(name, listener, phase); } };
}

/** 그림판 흉내. 부른 것과 정한 값을 차례로 적는다. */
function fakeCanvas(log: unknown[], noPicture: boolean): void {
  const pen = new Proxy({}, {
    get: (_, name) => (...args: unknown[]) => { log.push([String(name), ...args.map((arg) => (arg instanceof HTMLCanvasElement ? `${arg.width}x${arg.height}` : arg))]); },
    set: (_, name, value) => { log.push([`${String(name)}=`, value]); return true; },
  });
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(pen as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done, type) => {
    log.push(['toBlob', type]);
    done(noPicture ? null : new Blob(['그림'], { type: String(type) }));
  });
}

/** 폼에 넣은 것을 넣은 그대로 적는다. 시험용 브라우저는 파일 이름을 따로 준 것을 잊어버린다. */
function watchForms(): (body: unknown) => unknown {
  const filled = new WeakMap<object, unknown[]>();
  const append = FormData.prototype.append;
  vi.spyOn(FormData.prototype, 'append').mockImplementation(function record(this: FormData, name: string, value: string | Blob, file?: string) {
    const entry = typeof value === 'string' ? [name, value] : [name, file, value.type, value.size];
    filled.set(this, [...(filled.get(this) ?? []), entry]);
    append.call(this, name, value as Blob);
  });
  return (body) => (body instanceof FormData ? filled.get(body) : body ?? null);
}

/** 되풀이 열쇠와, 자료를 받을 때의 `Accept` 는 새 도우미가 더 붙이는 머리글이라 견주지 않는다. */
function watchRequests(log: unknown[], keys: string[]): void {
  const inner = globalThis.fetch;
  const bodyOf = watchForms();
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    const { 'Idempotency-Key': key, Accept: _, ...headers } = (init.headers ?? {}) as Record<string, string>;
    if (key) keys.push(key);
    log.push({ url, method: init.method ?? 'GET', credentials: init.credentials, headers, body: bodyOf(init.body) });
    return inner(url, init);
  });
}

function fakeUpload(batches: Batch[]): void {
  Reflect.set(window, 'fomsUploadOrderAttachmentsBatch', (options: Batch['options']) => new Promise<void>((resolve, reject) => {
    batches.push({ options, finish: () => resolve(), break: reject });
  }));
}

function draw(rows: string): HTMLElement {
  const root = document.createElement('div');
  root.className = 'erp-construction-dashboard';
  root.innerHTML = rows + SHEET_HTML;
  document.body.append(root);
  const pad = need(root, '[data-foms-cgate-canvas]');
  pad.getBoundingClientRect = () => ({ left: 10, top: 20, width: 300, height: 100 }) as DOMRect;
  return root;
}

function picture(sheet: HTMLElement): object {
  return {
    html: sheet.outerHTML,
    note: need<HTMLTextAreaElement>(sheet, '[data-foms-cgate-note]').value,
    body: document.body.className,
    error: need(sheet, '[data-foms-cgate-error]').hidden,
  };
}

interface Outcome {
  /** 모습과, 그때까지 화면을 새로 읽은 횟수. */
  shots: { reloads: number }[];
  requests: unknown[];
  signals: unknown[];
  pen: unknown[];
  batches: unknown[];
  reloads: number;
  prevented: boolean[];
}

async function outcome(isNew: boolean, act: Act, options: Options): Promise<{ seen: Outcome; keys: string[] }> {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], now: NOW });
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue(options.userAgent ?? 'iPhone');
  let made = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => { made += 1; return `blob:${made}`; });
  const listeners = watchListeners();
  const server = startServer();
  server.on(STRUCTURED, () => saved(null));
  options.setup?.(server);
  const seen: Outcome = { shots: [], requests: [], signals: [], pen: [], batches: [], reloads: 0, prevented: [] };
  const keys: string[] = [];
  watchRequests(seen.requests, keys);
  fakeCanvas(seen.pen, options.noPicture ?? false);
  vi.spyOn(window.location, 'reload').mockImplementation(() => { seen.reloads += 1; });
  forget();
  Reflect.set(window, 'fomsShowToast', (text: string) => seen.signals.push(['알림', text]));
  const batches: Batch[] = [];
  if (!options.withoutUpload) fakeUpload(batches);
  if (!options.withoutWrite) runScript(WRITE);
  if (!isNew) HELPERS.forEach(runScript);
  const hear = (event: Event): void => { seen.signals.push([event.type, (event as CustomEvent).detail]); };
  document.addEventListener('foms:cgate-evidence', hear);
  const alwaysOn = listeners.alive.length;

  let openGate: (orderId: string) => void = () => undefined;
  const start = async (): Promise<void> => {
    if (isNew) {
      vi.resetModules();
      await import('../../../frontend/construction_home/main');
      openGate = (await import('../../../frontend/construction_home/gate/sheet')).openCompleteGate;
    } else {
      runScript(OLD_GATE);
      openGate = Reflect.get(window, 'openCompleteGate') as typeof openGate;
    }
  };
  const leave = (root: HTMLElement): void => {
    root.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
  };
  const root = draw(options.rows ?? '');
  await start();
  const world: World = {
    isNew, root, sheet: need(root, '[data-foms-cgate-sheet]'), server, batches,
    open: async (orderId = '77') => { openGate(orderId); await settle(); },
    tap: async (selector) => { need(world.sheet, selector).click(); await settle(); },
    keep: () => { seen.shots.push({ ...picture(world.sheet), reloads: seen.reloads }); },
    fire: async (target, name, values = {}) => {
      const event = Object.assign(new Event(name, { bubbles: true, cancelable: true }), values);
      target.dispatchEvent(event);
      seen.prevented.push(event.defaultPrevented);
      await settle();
    },
    comeBack: async () => {
      leave(world.root);
      document.body.className = '';
      world.root = draw(options.rows ?? '');
      world.sheet = need(world.root, '[data-foms-cgate-sheet]');
      await start();
    },
    wait: async (ms) => { vi.advanceTimersByTime(ms); await settle(); },
  };
  await act(world);
  await settle();
  world.keep();
  seen.batches = batches.map(({ options: { onFileDone: _, files, ...rest } }) => ({ ...rest, files: files.map((file) => file.name) }));
  leave(world.root);
  if (isNew) expect(listeners.alive.length, '화면을 떠난 뒤에도 문서에 남은 듣기').toBe(alwaysOn);
  listeners.clear();
  document.body.innerHTML = '';
  document.body.className = '';
  forget();
  vi.useRealTimers();
  vi.restoreAllMocks();
  return { seen, keys };
}

/** 옛것과 새것에 같은 일을 시켜 견주고, 새것의 결과를 돌려준다. */
export async function expectSame(act: Act, options: Options = {}): Promise<Outcome & { keys: string[] }> {
  const old = await outcome(false, act, options);
  const now = await outcome(true, act, options);
  expect(now.seen).toEqual(old.seen);
  return { ...now.seen, keys: now.keys };
}

export const errorOf = (world: World): string => need(world.sheet, '[data-foms-cgate-error]').textContent ?? '';
export const buttonOf = (world: World): HTMLButtonElement => need<HTMLButtonElement>(world.sheet, DONE_BUTTON);
