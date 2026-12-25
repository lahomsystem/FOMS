/** 옛 견적서 스크립트를 주문 스크립트와 함께 돌린 화면과 새 코드로 연 화면을 견주는 도우미. */
import { expect, vi } from 'vitest';
import confirmScript from '../../../static/js/orders/erp-channel-push-confirm.js?raw';
import sharedScript from '../../../static/js/orders/erp-order-shared.js?raw';
import previewScript from '../../../static/js/orders/estimate-preview.js?raw';
import columnsScript from '../../../static/js/orders/estimate-table-columns.js?raw';
import { nextTurn } from '../support/turn';
import { type Paper, paper } from './e3-8-both';
import { alerts, asked, clean, reset } from './old-shared';

type Answer = unknown;

/** 가짜 서버와 브라우저. 답을 여러 개 주면 차례대로 쓰고 마지막 것을 되풀이한다. */
export interface World {
  /** 견적서를 물으면 주는 답. */
  sheets?: Answer[];
  /** 주소에 든 글로 고르는 다른 답. */
  answers?: Record<string, Answer[]>;
  /** 좁은 화면인지. */
  phone?: boolean;
  iphone?: boolean;
  /** 다른 화면에 끼워 넣은 견적서. */
  embedded?: boolean;
  /** 그림을 뜨면 나오는 것. */
  captures?: ('ok' | 'fail' | 'empty')[];
  /** 뜬 그림을 화면에 띄우지 못한다. */
  brokenImage?: boolean;
  /** 공유 창을 여는 브라우저. */
  share?: 'ok' | 'no' | 'abort' | 'fail';
  noResizer?: boolean;
  loading?: boolean;
  /** 브라우저에 남겨 둔 칸 너비. */
  widths?: string;
}

export interface Desk {
  shot: (name: string) => void;
  ready: () => void;
  /** 본문만 새것으로 바꾸고 스크립트를 다시 싣는다. */
  swap: (html: string) => Promise<void>;
  settle: (ms?: number) => Promise<void>;
  /** 창 너비를 휴대폰이나 PC 로 바꾼다. */
  turnTo: (phone: boolean) => Promise<void>;
  /** 마지막에 단 손잡이를 끌어 칸 너비를 바꾼 것처럼 한다. */
  drag: (key: string, width: number) => void;
}
type Step = (desk: Desk) => unknown;

/** 답을 늦게 주려면 이것을 답 자리에 넣고 `give` 를 부른다. 두 쪽이 저마다 새로 만든다. */
export class Late {
  give: () => void = () => undefined;
  constructor(readonly answer: unknown) {}
  wait(): Promise<unknown> { return new Promise((done) => { this.give = () => done(this.answer); }); }
}
export class Broken { constructor(readonly status: number) {} }

const plainBody = (body: unknown) => (body instanceof FormData
  ? [...body.entries()].map(([name, value]) => [name, typeof value === 'string' ? value : [value.name, value.size, value.type]])
  : body);

function fetchFrom(world: World) {
  const left = Object.entries({ '/estimate-preview': world.sheets ?? [], ...world.answers }).map(([part, all]) => ({ part, answers: [...all] as unknown[] }));
  return async (url: string, options?: RequestInit) => {
    asked.push(['fetch', String(url), options?.method ?? 'GET', plainBody(options?.body)]);
    if (/^(blob|data):/.test(url) && !world.answers?.['blob:']) return new Response(blobs.get(url) ?? new Blob(['그림'], { type: 'image/png' }));
    const found = left.find(({ part }) => String(url).includes(part))?.answers ?? [];
    let next = found.length > 1 ? found.shift() : found[0] ?? { success: true };
    if (next instanceof Error) throw next;
    if (next instanceof Broken) return new Response('{}', { status: next.status });
    if (next instanceof Late) next = await next.wait();
    return new Response(JSON.stringify(next));
  };
}

let made = 0;
const blobs = new Map<string, Blob>();
let phone = false;
let watchers: (() => void)[] = [];
let grip: { options: { onResize: () => void }; table: HTMLElement } | null = null;

/** 공용 손잡이 스크립트처럼 표 앞에 손잡이 칸을 두고 창 크기를 듣는다. */
class FakeResizer {
  onResize = () => { asked.push(['손잡이 맞춤']); };
  constructor(table: HTMLElement, options: { onResize: () => void }) {
    asked.push(['손잡이 닮', JSON.stringify(options)]);
    table.insertAdjacentHTML('beforebegin', '<div class="grip-container"></div>');
    window.addEventListener('resize', this.onResize);
    grip = { options, table };
  }
  destroy() { asked.push(['손잡이 뗌']); }
}

function fakeImages(world: World): void {
  const results = [...world.captures ?? []];
  const canvas = { width: 1400, height: 2000, toBlob: (done: (blob: Blob) => void) => done(new Blob(['그림'], { type: 'image/png' })), toDataURL: () => 'data:image/png;base64,AAAA' };
  const html2canvas = async (page: HTMLElement) => {
    asked.push(['그림 뜸', page.outerHTML]);
    const result = results.shift() ?? 'ok';
    if (result === 'fail') throw new Error('못 뜸');
    return result === 'empty' ? { ...canvas, toBlob: (done: (blob: Blob) => void) => done(new Blob([])) } : canvas;
  };
  Reflect.set(window, 'html2canvas', html2canvas);
  made = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => { made += 1; blobs.set(`blob:${made}`, blob as Blob); return `blob:${made}`; });
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { asked.push(['놓아줌', url]); });
  vi.spyOn(HTMLImageElement.prototype, 'complete', 'get').mockReturnValue(true);
  vi.spyOn(HTMLImageElement.prototype, 'naturalWidth', 'get').mockReturnValue(world.brokenImage ? 0 : 10);
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function clicked(this: HTMLAnchorElement) {
    asked.push(['내려받음', this.download, this.getAttribute('href')]);
  });
}

function fakeShare(kind: World['share']): void {
  if (!kind) return;
  const share = async ({ files, title }: { files: File[]; title: string }) => {
    asked.push(['공유', files.map((file) => [file.name, file.type]), title]);
    if (kind === 'abort') throw Object.assign(new Error('닫음'), { name: 'AbortError' });
    if (kind === 'fail') throw new Error('공유 안 됨');
  };
  Object.defineProperty(navigator, 'share', { configurable: true, value: share });
  Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => kind !== 'no' });
}

function fakeScreen(world: World): void {
  phone = !!world.phone;
  watchers = [];
  grip = null;
  Reflect.set(window, 'innerWidth', phone ? 390 : 1400);
  window.matchMedia = ((query: string) => ({
    get matches() { return query.includes('max-width: 991') ? phone : !phone; },
    addEventListener: (_: string, heard: () => void) => { watchers.push(heard); },
    removeEventListener: () => undefined,
  })) as unknown as typeof window.matchMedia; // noqa: FOMS1 — 쓰는 칸만 있는 가짜다
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(700);
  if (world.iphone) vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('iPhone');
  if (!world.noResizer) Reflect.set(window, 'ColumnResizer', FakeResizer);
  localStorage.clear();
  sessionStorage.setItem('erp-estimate-items-table', '낡은 너비');
  if (world.widths !== undefined) localStorage.setItem('foms.estimatePane.columnWidths.v1', world.widths);
}

const modalOf = (el: Element) => ({
  show: () => { asked.push(['창 띄움', el.id]); },
  hide: () => { asked.push(['창 닫음', el.id]); el.dispatchEvent(new Event('hidden.bs.modal')); },
});

function fakes(world: World): void {
  vi.useFakeTimers({
    now: new Date(2026, 2, 5, 9, 20, 7),
    toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'requestAnimationFrame', 'cancelAnimationFrame', 'Date'],
  });
  vi.spyOn(Math, 'random').mockReturnValue(0.123456789);
  for (const name of ['warn', 'error'] as const) {
    vi.spyOn(console, name).mockImplementation((...words) => { asked.push([name, ...words.map(String)]); });
  }
  vi.stubGlobal('fetch', fetchFrom(world));
  vi.spyOn(document, 'readyState', 'get').mockReturnValue(world.loading ? 'loading' : 'interactive');
  fakeImages(world);
  fakeShare(world.share);
  fakeScreen(world);
  const page = {
    flatpickr: () => undefined,
    ErpDateMulti: { attach: () => ({ selectedDates: [], open: () => undefined, setDate: () => undefined, clear: () => undefined, redraw: () => undefined, formatDate: () => '' }) },
    bootstrap: { Modal: Object.assign(function Modal(el: Element) { return modalOf(el); }, { getInstance: modalOf, getOrCreateInstance: modalOf }) },
    fomsBindAttachmentPreviewImageZoom: (body: HTMLElement, hooks: { ensureModalReset: () => void }) => { asked.push(['확대', body.id]); hooks.ensureModalReset(); },
    fomsBindAttachmentPreviewModalZoomReset: (modal: HTMLElement, body: string) => { asked.push(['확대 되돌림', modal.id, body]); },
  };
  for (const [name, value] of Object.entries(page)) Reflect.set(window, name, value);
}

/** 문서와 창에 건 듣기는 다음 판에 남지 않게 적어 두었다가 뗀다. */
function watchListeners(): () => void {
  const bound: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];
  for (const target of [document, window] as EventTarget[]) {
    const real = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((...given: Parameters<EventTarget['addEventListener']>) => {
      bound.push([target, given]);
      real(...given);
    });
  }
  return () => { for (const [target, [kind, heard, options]] of bound) target.removeEventListener(kind, heard, options); };
}

function look(name: string) {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea, button')];
  return {
    name,
    html: document.body.innerHTML,
    cells: cells.map((cell) => [cell.id, cell.value, cell.disabled, cell.hidden]),
    asked: [...asked],
    alerts: [...alerts],
    seen: ['__erpLastStructuredData', '__erpLastMutationVersion'].map((key) => Reflect.get(window, key) as unknown),
    widths: localStorage.getItem('foms.estimatePane.columnWidths.v1'),
    oldWidths: sessionStorage.getItem('erp-estimate-items-table'),
  };
}

// 진짜 화면에서는 맨 바깥 함수가 저절로 window 에 올라간다. 여기서는 함수 안에서 돌리므로 직접 올린다.
const oldPage = [confirmScript, sharedScript, 'window.erpSaveStructured = erpSaveStructured;', previewScript, columnsScript].join('\n;');
const runOld = () => { new Function(oldPage)(); };

/** 시작 파일은 화면을 갈아 끼워도 처음 돈 묶음을 이어 쓴다. */
async function openNew(): Promise<() => void> {
  vi.resetModules();
  const { startPushConfirm } = await import('../../../frontend/order_edit/panels/push-confirm');
  const { startErpOrderShared } = await import('../../../frontend/order_edit/shared/start');
  const { startEstimatePreview } = await import('../../../frontend/order_edit/estimate/preview');
  const { startEstimateColumns } = await import('../../../frontend/order_edit/estimate/columns');
  return () => { startPushConfirm(); startErpOrderShared(); startEstimatePreview(); startEstimateColumns(); };
}

async function run(html: string, step: Step, world: World, kind: 'old' | 'new') {
  clean();
  document.body.className = world.embedded ? 'foms-edit-embedded' : '';
  const start = kind === 'old' ? runOld : await openNew();
  fakes(world);
  const unbind = watchListeners();
  document.body.innerHTML = html;
  const shots: ReturnType<typeof look>[] = [];
  const settle = async (ms = 100) => {
    for (let turn = 0; turn < 4; turn += 1) await nextTurn();
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 4; turn += 1) await nextTurn();
  };
  const desk: Desk = {
    shot: (name) => { shots.push(structuredClone(look(name))); },
    ready: () => { document.dispatchEvent(new Event('DOMContentLoaded')); },
    swap: async (next) => {
      document.body.innerHTML = next;
      start();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await settle();
    },
    settle,
    turnTo: async (next) => {
      phone = next;
      Reflect.set(window, 'innerWidth', phone ? 390 : 1400);
      for (const heard of watchers) heard();
      window.dispatchEvent(new Event('resize'));
      await settle(400);
    },
    drag: (key, width) => {
      grip!.table.querySelector<HTMLElement>(`col[data-col-key="${key}"]`)!.style.width = `${width}px`;
      grip!.options.onResize();
    },
  };
  try {
    start();
    desk.shot('실음');
    await step(desk);
    await settle();
    desk.shot('끝');
    return { shots, asked: [...asked], alerts: [...alerts], watching: watchers.length };
  } finally {
    unbind();
    vi.clearAllTimers();
    vi.useRealTimers();
    for (const name of ['share', 'canShare']) Reflect.deleteProperty(navigator, name);
    reset();
  }
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
export async function same(html: string, step: Step, world: () => World = () => ({})) {
  const before = await run(html, step, world(), 'old');
  const after = await run(html, step, world(), 'new');
  expect(after.shots).toEqual(before.shots);
  return { ...after, text: JSON.stringify(after.shots) };
}

/** 옛것과 새것을 돌려 결과만 준다. 일부러 달라진 것을 볼 때 쓴다. */
export const each = async (html: string, step: Step, world: () => World = () => ({})) => ({
  before: await run(html, step, world(), 'old'),
  after: await run(html, step, world(), 'new'),
});

const HIDDEN = 'erp-est-hidden';
const marks = (tag: string, names: string) => names.split(' ').map((name) => `<${tag} id="est-${name}"></${tag}>`).join('');
const KEYS = ['name', 'spec', 'color', 'qty', 'amount'];

/** 견적서 칸. 고치기 전 템플릿에서 스크립트가 만지는 칸만 둔다. */
export const pane = `
<button id="erp-estimate-tab"></button>
<input id="erp-free-input-text"><input id="erp-free-input-amount"><input id="erp-other"><input id="erp-field" data-erp="x">
<div id="est-toolbar" class="${HIDDEN}"><button id="btn-est-reset-column-widths"></button>
  <button id="btn-est-channel-push" class="erp-pro-btn--primary" disabled>보내기</button><button id="btn-est-export" disabled>저장</button></div>
<div id="est-loading" class="${HIDDEN}"></div><div id="est-empty" class="${HIDDEN}"><p id="est-empty-msg">비었다</p></div>
<div id="est-mobile-preview" class="${HIDDEN}"><img id="est-mobile-preview-img"></div>
<div id="est-mobile-preview-fallback" class="${HIDDEN}"><p id="est-mobile-preview-fallback-msg"></p></div>
<div id="est-viewport" class="${HIDDEN}"><div id="est-document"><img id="est-logo-img" data-factory2-src="/2.png" data-lahom-src="/1.png" data-haud-src="/0.png"><img id="est-stamp-img" data-factory2-src="/s2.png" data-default-src="/s1.png">
  ${marks('span', 'estimate-number company-name company-ceo company-biznum company-address company-industry company-phone company-center customer-name customer-phone site-address estimate-date construction-date manager-name manager-phone')}
  <table id="erp-estimate-items-table"><colgroup>${KEYS.map((key) => `<col data-col-key="${key}">`).join('')}</colgroup>
    <thead><tr>${KEYS.map((key) => `<th data-col-key="${key}"></th>`).join('')}</tr></thead>
    <tbody id="est-items-tbody"><tr id="est-items-empty"><td></td></tr></tbody></table>
  ${marks('div', 'pay-accounts pay-notice total-amount free-input-rows deposit-row deposit-amount discount-row discount-amount balance-amount created-date legal-notice')}
</div></div>
<div id="erpEstimatePreviewModal"><div id="erp-estimate-preview-body"></div><button id="btn-est-preview-save" hidden>사진에 저장</button></div>`;

export const page = (more: Paper = {}, inside = pane) => paper({ ...more, more: inside });
