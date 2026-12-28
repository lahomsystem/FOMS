/** PC 처리 단추 시험의 도우미. 옛 스크립트와 새 모듈에 같은 일을 시키고, 화면과 보낸 요청을 견준다. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import type { UploadOptions, UploadResult } from '../../../frontend/shell/bridges/photos';
import { need, plainHtml } from '../support/screen';
import { startServer } from '../support/server';
import type { Server } from '../support/server';
import { nextTurn } from '../support/turn';

export const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const MODALS = plainHtml(read('templates/construction_home/pc/modals.html'));
const REASON_HTML = plainHtml(read('templates/partials/shared/foms_reason_sheet.html'));
const COMMON = ['static/js/foms/foms-reason-sheet.js', 'static/js/foms/as-photo-input.js', 'static/js/cs/as-finish-ask.js'].map(read);
const OLD_VISIT = read('static/js/construction/foms-visit-items.js');
/** 옛 스크립트의 함수는 전역 이름이었다. 함수로 감싸 돌리므로 그 이름을 밖에 내건다. */
const OLD_FUNCTIONS = [
  'startConstruction', 'completeConstruction', 'constructionFail', 'reuploadConstructionPhotos', 'openAsAcceptModal', 'openAsReuploadModal',
  'submitConstructionComplete', 'submitConstructionReupload', 'submitAsAccept',
];
const OLD_WORK = `${read('static/js/construction/dashboard.js')}\nObject.assign(window, { ${OLD_FUNCTIONS.join(', ')} });`;
/** 옛 템플릿의 창 단추에 적혀 있던 onclick. */
const OLD_CLICKS: [string, string][] = [['complete', 'submitConstructionComplete'], ['reupload', 'submitConstructionReupload'], ['as', 'submitAsAccept']];
const HUNG = [
  ...OLD_FUNCTIONS, 'openCompleteGate', '__FOMS_CONSTR_ACTION_CLICK_BOUND', '__FOMS_REASON_SHEET_BOUND', 'FomsReasonSheet', 'FomsVisitItems',
  'FomsAsFinishAsk', 'FomsAdminOverride', 'fomsPrepAsPhotoInput', 'fomsUploadOrderAttachmentsBatch', 'fomsShowToast', 'bootstrap', 'fomsHub',
];
const ACTIONS = ['startConstruction', 'completeConstruction', 'constructionFail', 'reuploadConstructionPhotos', 'openAsAcceptModal', 'openAsReuploadModal', 'openCompleteGate', 'noSuchAction'];

/** 나눠 시공하는 줄의 날은 오늘에서 13일 안이라야 그대로 쓰인다. 언제 돌려도 같게 시계를 멈춘다. */
const VISIT_DAY = '2026-12-14';
const NOW = new Date('2026-12-16T09:00:00');

export const SWAPPED = 'foms:main-content-swapped';
export const HOME = '/erp/construction/dashboard';
export const picture = (name: string): File => new File(['x'], name, { type: 'image/jpeg' });

type Upload = (options: UploadOptions) => Promise<UploadResult>;

export interface Options {
  setup?: (server: Server) => void;
  upload?: Upload;
  /** 관리자 강제 진행 창의 답. 없으면 그 스크립트가 실리지 않은 화면이다. */
  override?: () => unknown;
  /** 나눠 시공하는 주문의 줄. */
  split?: boolean;
  remaining?: string;
  userId?: string;
  direct?: boolean;
  /** 처음 물음에 [취소]를 누른다. */
  declines?: boolean;
  without?: string[];
}

export interface World {
  root: HTMLElement;
  server: Server;
  isNew: boolean;
  act(action: string): Promise<void>;
  tap(selector: string): Promise<void>;
  choose(kind: 'complete' | 'reupload' | 'as', ...names: string[]): void;
  fill(selector: string, text: string): void;
  status(kind: 'complete' | 'reupload' | 'as'): string;
  leave(): Promise<void>;
  comeBack(): Promise<void>;
  settle(): Promise<void>;
  keep(): void;
}

export interface Outcome {
  shots: string[];
  requests: { url: string; method: string; credentials: string; headers: object; body: unknown }[];
  /** 물음 · 알림 · 창 열고 닫기 · 새로 고침을 일어난 차례대로 적는다. */
  steps: string[];
  uploads: unknown[];
  overrides: unknown[];
}

/** 두 장씩 끝나는 것처럼 진행을 알리고 모두 올라갔다고 답한다. */
export const uploadAll: Upload = async ({ files, onPrepareProgress, onUploadProgress }) => {
  const total = files.length;
  onPrepareProgress?.({ done: total, total });
  onUploadProgress?.({ done: total / 2 + 0.2, total });
  return { ok: total, total, results: files.map((_, i) => ({ success: true, attachment: { id: 900 + i } })) };
};

const settle = async (): Promise<void> => { for (let i = 0; i < 20; i += 1) await nextTurn(); };
const runScript = (source: string): void => { new Function(source)(); };
const forget = (): void => { for (const name of HUNG) Reflect.deleteProperty(window, name); };
/** 옛것은 너비를 바로 적고 새것은 CSS 변수로 적는다. */
const sameBar = (text: string): string => text.replace(/style="(?:width|--foms-cons-progress): ?(\d+%);?"/g, 'data-bar="$1"');

function rowHtml({ split, remaining }: Options): string {
  const extra = `${split ? ` data-visit-date="${VISIT_DAY}"` : ''}${remaining ? ` data-remaining-construction="${remaining}"` : ''}`;
  const buttons = ACTIONS.map((action) => `<button class="erp-construction-action" data-order-id="12" data-action="${action}"><i></i></button>`);
  const open = ['openAsAcceptModal', 'openAsReuploadModal'].map((action) => `<button class="erp-construction-action" data-order-id="12" data-as-open="1" data-action="${action}"></button>`);
  return `<div data-row data-order-id="12"${extra}>${buttons.join('')}<p>${open.join('')}</p>
    <button class="erp-construction-action" data-action="startConstruction" data-no-order></button></div>`;
}

/** 시험 환경에서는 파일 칸에 파일을 넣을 수 없어 흉내 낸다. 값을 비우면 고른 파일도 비운다. */
function fakeFiles(input: HTMLInputElement): void {
  let files: File[] = [];
  Object.defineProperty(input, 'files', { configurable: true, get: () => files, set: (next: File[]) => { files = next; } });
  Object.defineProperty(input, 'value', { configurable: true, get: () => '', set: () => { files = []; } });
}

function draw(options: Options, isNew: boolean): HTMLElement {
  const root = document.createElement('div');
  root.className = 'erp-construction-dashboard';
  root.innerHTML = `${rowHtml(options)}<div data-foms-cgate-sheet hidden></div>${MODALS}
    <div id="foms-construction-config" data-foms-direct-upload="${options.direct ? 'true' : 'false'}"></div>${REASON_HTML}`;
  need(root, '#erp-dashboard-config').setAttribute('data-current-user-id', options.userId ?? '7');
  root.querySelectorAll<HTMLInputElement>('input[type="file"]').forEach(fakeFiles);
  if (!isNew) {
    for (const [kind, name] of OLD_CLICKS) need(root, `#erp-cons-${kind}-btn`).addEventListener('click', () => { void (Reflect.get(window, name) as () => unknown)(); });
  }
  document.body.append(root);
  return root;
}

function fakeBootstrap(steps: string[]): void {
  const made = new WeakMap<Element, Modal>();
  class Modal {
    constructor(readonly element: Element) { made.set(element, this); }
    static getInstance(element: Element): Modal | null { return made.get(element) ?? null; }
    static getOrCreateInstance(element: Element): Modal { return made.get(element) ?? new Modal(element); }
    show(): void { steps.push(`열림 ${this.element.id}`); }
    hide(): void { steps.push(`닫힘 ${this.element.id}`); }
  }
  Reflect.set(window, 'bootstrap', { Modal });
}

function watchBrowser(steps: string[], declines = false): void {
  vi.stubGlobal('alert', (text: unknown) => { steps.push(`알림 ${String(text)}`); });
  vi.stubGlobal('confirm', (text: string) => { steps.push(`물음 ${text}`); return !declines; });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { steps.push('새로 고침'); });
  vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { steps.push(`이동 ${url}`); });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  Reflect.set(window, 'fomsShowToast', (text: string) => { steps.push(`토스트 ${text}`); });
  const later = globalThis.setTimeout;
  vi.stubGlobal('setTimeout', (run: () => void, wait = 0) => {
    if (wait >= 1000) steps.push(`기다림 ${wait}`);
    return later(run, 0);
  });
}

/** 새 도우미가 자료를 받을 때 더 붙이는 `Accept` 와, 적지 않아도 같은 `credentials` 의 기본값은 맞춰 놓고 견준다. */
function watchRequests(requests: Outcome['requests']): void {
  const inner = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    const { Accept: _, ...headers } = (init.headers ?? {}) as Record<string, string>;
    requests.push({ url, method: init.method ?? 'GET', credentials: init.credentials ?? 'same-origin', headers, body: init.body });
    return inner(url, init);
  });
}

function hangHelpers(seen: Outcome, { upload = uploadAll, override, without = [] }: Options): void {
  COMMON.forEach(runScript);
  fakeBootstrap(seen.steps);
  Reflect.set(window, 'fomsUploadOrderAttachmentsBatch', (options: UploadOptions) => {
    seen.uploads.push({ ...options, files: options.files.map(({ name }) => name), onPrepareProgress: null, onUploadProgress: null });
    return upload(options);
  });
  if (override) {
    Reflect.set(window, 'FomsAdminOverride', { retry: async (request: unknown) => { seen.overrides.push(JSON.parse(JSON.stringify(request))); return override(); } });
  }
  for (const name of without) Reflect.deleteProperty(window, name);
}

/** 옛 스크립트는 문서에 단 듣기를 스스로 떼지 않아 시험이 대신 뗀다. */
function watchListeners(): () => void {
  const added: [string, EventListenerOrEventListenerObject][] = [];
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject, options?: boolean | AddEventListenerOptions) => {
    added.push([name, listener]);
    add(name, listener, options);
  });
  return () => { for (const [name, listener] of added) document.removeEventListener(name, listener); };
}

async function start(isNew: boolean): Promise<void> {
  if (!isNew) {
    // 완료 준비 창은 다른 파일이 연다. 옛 스크립트는 그 이름이 있는지만 보고 단추를 그린다.
    Reflect.set(window, 'openCompleteGate', () => undefined);
    runScript(OLD_VISIT);
    runScript(OLD_WORK);
    return;
  }
  vi.resetModules();
  await import('../../../frontend/construction_home/main');
}

function worldOf(isNew: boolean, options: Options, server: Server, seen: Outcome): World {
  const world: World = {
    root: draw(options, isNew), server, isNew, settle,
    act: (action) => world.tap(`[data-row] > [data-action="${action}"] i`),
    tap: async (selector) => {
      const target = need(world.root, selector);
      if (!target.matches(':disabled')) target.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      await settle();
    },
    choose: (kind, ...names) => {
      const input = need<HTMLInputElement>(world.root, `#erp-cons-${kind}-input`);
      Reflect.set(input, 'files', names.map(picture));
      input.dispatchEvent(new Event('change', { bubbles: true }));
    },
    fill: (selector, text) => { need<HTMLTextAreaElement>(world.root, selector).value = text; },
    status: (kind) => (need(world.root, `#erp-cons-${kind}-status`).textContent ?? '').trim(),
    leave: async () => {
      world.root.remove();
      document.dispatchEvent(new Event(SWAPPED));
      await settle();
    },
    comeBack: async () => {
      world.root = draw(options, isNew);
      await start(isNew);
      await settle();
    },
    keep: () => {
      const copy = world.root.cloneNode(true) as HTMLElement;
      copy.removeAttribute('data-started');
      const values = Array.from(world.root.querySelectorAll<HTMLInputElement>('.modal input, .modal textarea'), ({ id, value, disabled }) => `${id}=${value}${disabled ? ' 꺼짐' : ''}`);
      seen.shots.push(sameBar(copy.outerHTML), values.join('\n'));
    },
  };
  return world;
}

type Act = (world: World) => Promise<void>;

async function outcome(isNew: boolean, act: Act, options: Options): Promise<Outcome> {
  forget();
  vi.useFakeTimers({ toFake: ['Date'], now: NOW });
  const seen: Outcome = { shots: [], requests: [], steps: [], uploads: [], overrides: [] };
  const clear = watchListeners();
  const server = startServer();
  options.setup?.(server);
  watchRequests(seen.requests);
  watchBrowser(seen.steps, options.declines);
  hangHelpers(seen, options);
  const world = worldOf(isNew, options, server, seen);
  try {
    await start(isNew);
    await act(world);
    world.keep();
    await world.leave();
  } finally {
    clear();
    document.body.innerHTML = '';
    forget();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.useRealTimers();
  }
  return seen;
}

/** 옛것과 새것에 같은 일을 시켜 견주고, 새것의 결과를 돌려준다. */
export async function expectSame(act: Act, options: Options = {}): Promise<Outcome> {
  const old = await outcome(false, act, options);
  const now = await outcome(true, act, options);
  expect(now).toEqual(old);
  return now;
}

/** 옛 화면에는 없던 이음새를 볼 때 새 모듈만 돌린다. */
export const runNew = (act: Act, options: Options = {}): Promise<Outcome> => outcome(true, act, options);
