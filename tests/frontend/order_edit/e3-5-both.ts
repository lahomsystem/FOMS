/** AS 접수 창을 옛 스크립트와 새 코드로 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import template from '../../../templates/order_edit/order_tab/as_receive_modal.html?raw';
import oldScript from '../../../static/js/orders/erp-order-shared.js?raw';
import { nextTurn } from '../support/turn';
import { alerts, asked, clean, loadOld } from './old-shared';

/** 이어지는 주문 저장은 이 시험의 몫이 아니므로 부른 것만 적고 정해 준 답을 돌려준다. */
const after = vi.hoisted(() => ({ calls: [] as unknown[], saved: undefined as unknown }));
const later = {
  erpSaveStructured: async (options: unknown) => { after.calls.push(['주문 저장', options]); return after.saved; },
  erpShowLatestAfterAsRegister: async (id: number) => { after.calls.push(['새 값 받기', id]); },
};
vi.mock('../../../frontend/order_edit/shared/save', async (load) => ({
  ...await load<object>(), erpSaveStructured: (options: unknown) => later.erpSaveStructured(options),
}));
vi.mock('../../../frontend/order_edit/shared/load', async (load) => ({
  ...await load<object>(), erpShowLatestAfterAsRegister: (id: number) => later.erpShowLatestAfterAsRegister(id),
}));

export interface Api {
  init: () => void;
  open: (id: number, stage?: string | null, options?: { reregister?: boolean }) => boolean;
  fromUrl: () => boolean;
  append: (files?: File[] | null) => void;
  preview: (files: File[]) => void;
}
export interface Side {
  api: Api;
  /** 그 쪽이 읽고 쓰는 전역. */
  page: (name: string) => unknown;
  shot: () => void;
  /** 화면을 갈아 끼울 때처럼 새 코드를 처음부터 다시 돌리고 창을 묶는다. 옛 스크립트는 다시 돌지 않으므로 묶기만 한다. */
  swap: (html: string) => Promise<void>;
}
type Loaded = Omit<Side, 'shot' | 'swap'>;

const source = oldScript.replace(/\r\n/g, '\n');
const INNER = [
  'erpRenderAsReceiveFilePreview', 'erpAsReceiveWorkerNames', 'erpAsReceiveWorkersKept', 'erpAsReceiveCanReseedBilling',
  'erpOpenAsReceiveModal', 'erpNotifyAsReceiveResult', 'erpSetStatus', 'erpResolveCurrentOrderId', 'erpShowRegisteredAsStatus',
  'erpFocusWithoutScroll', 'erpApplyAsOwnersAfterRegister', 'erpApplyAsRegisterWorkers',
];

function oldSide(): Loaded {
  const { api, page: own } = loadOld([...INNER, 'erpMaybeOpenAsReintakeFromUrl', 'erpAppendAsReceiveFiles']);
  oldOwn = own as Record<string, unknown>;
  const inner = { ...api, ...later } as unknown as Record<string, never>;
  const page = new Proxy(own, { get: (_, key: string) => (key in own ? own[key] : Reflect.get(window, key)) });
  const start = source.indexOf('(function initAsReceiveModal()');
  const text = source.slice(start + 1, source.indexOf('\n    })();', start) + '\n    }'.length);
  const names = [...INNER, 'erpSaveStructured', 'erpShowLatestAfterAsRegister'];
  const init: () => void = new Function('window', ...names, `${text}\nreturn initAsReceiveModal;`)(page, ...names.map((name) => inner[name]));
  return {
    api: {
      init, open: inner.erpOpenAsReceiveModal!, fromUrl: inner.erpMaybeOpenAsReintakeFromUrl!,
      append: inner.erpAppendAsReceiveFiles!, preview: inner.erpRenderAsReceiveFilePreview!,
    },
    page: (name) => Reflect.get(page, name),
  };
}

async function newSide(): Promise<Loaded> {
  vi.resetModules();
  const form = await import('../../../frontend/order_edit/shared/as-receive-form');
  const main = await import('../../../frontend/order_edit/shared/as-receive');
  const files = await import('../../../frontend/order_edit/shared/as-receive-files');
  return {
    api: {
      init: form.initAsReceiveModal, open: main.erpOpenAsReceiveModal, fromUrl: main.erpMaybeOpenAsReintakeFromUrl,
      append: files.erpAppendAsReceiveFiles, preview: files.erpRenderAsReceiveFilePreview,
    },
    page: (name) => Reflect.get(window, name),
  };
}

const text = template.replace(/\r\n/g, '\n');
const from = text.indexOf('<div class="modal fade" id="asReceiveModal"');
/** 진짜 창. 시공이 남은 단계 목록만 서버 대신 채운다. */
export const MODAL = text.slice(from, text.indexOf('\n</div>', from) + 7)
  .replace(/\{\{ foms_as_worker_kept_stages\(\)\|tojson \}\}/, '["DRAWING","PRODUCTION","CONSTRUCTION"]')
  .replace(/\{#[\s\S]*?#\}|\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\}/g, '');
export const PAGE = `
  <button data-erp-as-receive-open data-order-id="7">AS 접수</button>
  <button data-erp-as-reregister-open data-order-id="7">AS 접수 수정</button>
  <span id="erp-status-text"></span><input type="checkbox" id="erp-regional-order"><input id="erp-partner-load-date">
  <input id="erp-construction-date"><div><label for="erp-construction-workers">시공</label><input id="erp-construction-workers" value="홍길동"></div>
  <select id="erp-workflow-stage"><option value="CONSTRUCTION">시공</option><option value="CS">CS</option><option value="COMPLETED">완료</option></select>
  ${MODAL}`;

export const el = <T extends HTMLElement = HTMLInputElement>(selector: string): T => {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`${selector} 이 없습니다`);
  return found;
};
/** 옛 스크립트가 고쳐 쓴 전역은 옛 스크립트 쪽 값에도 넣어야 읽힌다. */
let oldOwn: Record<string, unknown> = {};
export const set = (values: Record<string, unknown>) => {
  for (const [name, value] of Object.entries(values)) {
    Reflect.set(window, name, value);
    if (name in oldOwn) oldOwn[name] = value;
  }
};
export const click = async (selector: string) => { el(selector).click(); for (let i = 0; i < 12; i += 1) await nextTurn(); };
export const check = (selector: string) => { const box = el(selector); box.checked = true; box.dispatchEvent(new Event('change', { bubbles: true })); };
export const file = (name: string, type: string, size = 3) => {
  const one = new File(['abc'], name, { type, lastModified: 1 });
  if (size !== 3) Object.defineProperty(one, 'size', { value: size });
  return one;
};
export const saveAnswers = (value: unknown) => { after.saved = value; };

/** 부른 것을 적는 가짜 창. 열고 닫을 때 진짜처럼 알린다. */
function fakeModal() {
  const make = (box: HTMLElement) => ({
    show: () => { asked.push(['창 열기', box.id]); box.dispatchEvent(new Event('shown.bs.modal')); },
    hide: () => { asked.push(['창 닫기', box.id]); box.dispatchEvent(new Event('hidden.bs.modal')); },
  });
  return { Modal: { getOrCreateInstance: make, getInstance: make } };
}

type Answers = Record<string, unknown>;
/** 주소 끝이 맞는 답을 준다. 답이 함수면 부른 값을 기다린다. */
export function answers(table: Answers): void {
  set({ fetch: vi.fn(async (url: string, options: RequestInit = {}) => {
    const body = options.body instanceof FormData
      ? [...options.body.entries()].map(([key, value]) => [key, value instanceof File ? value.name : value]) : options.body;
    asked.push([url, options.method, options.headers, body]);
    const key = Object.keys(table).find((end) => url.endsWith(end));
    const found = key ? table[key] : { success: false };
    const ready = typeof found === 'function' ? await found() : found;
    if (ready instanceof Error) throw ready;
    return new Response(JSON.stringify(ready));
  }) });
}

const GLOBALS = [
  '__erpAsReceivePreviousStage', '__erpAsReceiveTargetId', '__erpAsReceiveSubmitted', '__erpAsReceiveMode', '__erpAsReceiveDraftKey',
  '__erpShippingScheduledDate', '__erpLastMutationVersion', '__erpLastStructuredData',
];

function look(page: Side['page']) {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')];
  const pasted = page('__erpAsReceiveClipboardFiles');
  return structuredClone({
    html: document.body.innerHTML,
    cells: cells.map((one) => [one.id, one.type === 'file' ? [...one.files ?? []].map((f) => f.name) : one.value, one.checked, one.disabled, one.placeholder]),
    globals: GLOBALS.map((name) => [name, page(name)]),
    pasted: Array.isArray(pasted) ? pasted.map((f: File) => f.name) : pasted,
    focused: document.activeElement?.id,
    asked: [...asked], alerts: [...alerts], after: [...after.calls],
  });
}

async function run(html: string, step: (side: Side) => unknown, make: () => Loaded | Promise<Loaded>) {
  clean();
  oldOwn = {};
  window.history.replaceState(null, '', '/');
  after.calls.length = 0;
  after.saved = { success: true };
  document.body.innerHTML = html;
  set({ bootstrap: fakeModal(), __erpStructuredLoadSucceeded: true, fomsShowToast: (words: string) => { asked.push(['알림', words]); } });
  answers({});
  let number = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${number += 1}`);
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { asked.push(['지움', url]); });
  vi.spyOn(console, 'error').mockImplementation((...words) => { asked.push(['console', ...words.map(String)]); });
  const side = await make();
  const shots: ReturnType<typeof look>[] = [];
  const shot = () => { shots.push(look(side.page)); };
  const swap = async (next: string) => {
    document.body.innerHTML = next;
    if (make === newSide) Object.assign(side.api, (await make()).api);
    side.api.init();
  };
  const result = await step({ ...side, shot, swap });
  for (let i = 0; i < 12; i += 1) await nextTurn();
  shot();
  vi.restoreAllMocks();
  return { result, shots };
}

/** 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
export async function same(step: (side: Side) => unknown, html = PAGE) {
  const before = await run(html, step, oldSide);
  const now = await run(html, step, newSide);
  expect(now).toEqual(before);
  return { ...now, last: now.shots[now.shots.length - 1]! };
}
export const onlyNew = (step: (side: Side) => unknown, html = PAGE) => run(html, step, newSide);
