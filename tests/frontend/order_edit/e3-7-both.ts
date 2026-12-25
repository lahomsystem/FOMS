/** 첨부 올리기 · 크게 보기 · 주소 찾기를 옛 스크립트와 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import oldScript from '../../../static/js/orders/erp-order-shared.js?raw';
import zoomScript from '../../../static/js/foms/attachment-preview-zoom.js?raw';
import { nextTurn } from '../support/turn';
import { alerts, asked, clean, loadOld, reset } from './old-shared';

const load = {
  list: () => import('../../../frontend/order_edit/shared/attachments'),
  preview: () => import('../../../frontend/order_edit/shared/attachment-preview'),
  upload: () => import('../../../frontend/order_edit/shared/attachment-upload'),
  paste: () => import('../../../frontend/order_edit/shared/attachment-paste'),
  address: () => import('../../../frontend/order_edit/shared/address-search'),
  sections: () => import('../../../frontend/order_edit/shared/sections'),
  phone: () => import('../../../frontend/order_edit/shared/phone-format'),
};
type From<K extends keyof typeof load> = Awaited<ReturnType<(typeof load)[K]>>;
export type Api = Pick<From<'list'>, 'erpLoadAttachments'> & From<'preview'> & From<'upload'> & From<'paste'>
  & From<'address'> & From<'sections'> & From<'phone'>;

export interface Desk {
  api: Api;
  /** 지금 화면을 찍는다. */
  shot: () => void;
  /** 다른 화면으로 옮겨 간다. 시작 파일은 처음 돈 묶음을 이어 쓰므로 새것도 같은 함수에 번호만 바꿔 준다. */
  go: (html: string, orderId?: number) => Promise<Api>;
}
type Step = (desk: Desk) => unknown;

/** 옛 스크립트가 화면을 붙이면서 그 자리에서 돌리던 부분. 함수 이름이 없어 글로 잘라 온다. */
const INLINE = {
  bindAddressSearch: ['// ERP Order: 주소 입력 (통합', '// ERP Order: 연락처 자동 포맷 처리'],
  bindPhoneFormat: ['// ERP Order: 연락처 자동 포맷 처리', '// 기본 항목 1개'],
  initErpMobileSecNav: ['(function initErpMobileSecNav()', '\n    })();'],
} as const;
const SHARED = ['erpLoadAttachments', 'erpEnsureAttachmentPreviewModalZoomReset', 'erpOpenAttachmentPreview', 'erpUploadSelectedAttachments',
  'erpUploadCommonAttachmentFiles', 'erpDeleteAttachment', 'erpBindAttachmentPasteUpload', 'erpSetOrderId', 'escapeHtml', 'formatPhoneAuto'];

function openOld() {
  const { api, page } = loadOld(SHARED);
  const source = oldScript.replace(/\r\n/g, '\n');
  const named = api as unknown as Record<string, (...given: unknown[]) => unknown>;
  for (const [name, [from, to]] of Object.entries(INLINE)) {
    const start = source.indexOf(from);
    const end = source.indexOf(to, start) + (name === 'initErpMobileSecNav' ? to.length : 0);
    const run = new Function('escapeHtml', 'formatPhoneAuto', source.slice(start, end));
    named[name] = () => { run(named.escapeHtml, named.formatPhoneAuto); };
  }
  return { api: Object.assign({} as Api, api), page, setOrderId: (id: number) => { named.erpSetOrderId?.(id); } };
}

async function openNew(): Promise<Api> {
  vi.resetModules();
  const { erpLoadAttachments } = await load.list();
  return {
    erpLoadAttachments, ...await load.preview(), ...await load.upload(), ...await load.paste(),
    ...await load.address(), ...await load.sections(), ...await load.phone(),
  };
}

function look(page: object) {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select')];
  const pasted = Reflect.get(page, '__erpAsReceiveClipboardFiles') as File[] | undefined;
  return {
    html: document.body.innerHTML,
    cells: cells.map((cell) => [cell.id, cell.value, cell.multiple]),
    chosen: cells.map((cell) => Array.from(cell.files ?? []).map((file) => file.name)),
    focused: document.activeElement?.id,
    pasted: pasted?.map((file) => file.name),
    asked: [...asked],
    alerts: [...alerts],
  };
}

/** 주문 번호는 불러올 때 읽으므로 먼저 건다. */
function setOrder(orderId: number): void {
  Reflect.set(window, 'ORDER_ID', orderId);
  Reflect.set(window, 'ERP_ORDER_ENABLED', orderId > 0);
}

function fakes(): void {
  asked.length = 0;
  alerts.length = 0;
  for (const name of ['warn', 'error'] as const) {
    vi.spyOn(console, name).mockImplementation((...words) => { asked.push([name, ...words.map(String)]); });
  }
  vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => `blob:${(file as File).name}`);
  vi.useFakeTimers({
    now: new Date(2026, 2, 5, 9, 20, 7),
    toFake: ['setTimeout', 'clearTimeout', 'requestAnimationFrame', 'cancelAnimationFrame', 'Date'],
  });
  const show = (el: Element) => ({ show: () => { asked.push(['창 띄움', el.id]); el.classList.add('show'); }, hide: () => { asked.push(['창 닫음', el.id]); } });
  Reflect.set(window, 'bootstrap', { Modal: Object.assign(function Modal(el: Element) { return show(el); }, { getOrCreateInstance: show }) });
}

async function run(html: string, step: Step, orderId: number, kind: 'old' | 'new') {
  clean();
  setOrder(orderId);
  fakes();
  new Function(zoomScript)();
  const old = kind === 'old' ? openOld() : null;
  const page = old?.page ?? window;
  const shots: unknown[] = [];
  document.body.innerHTML = html;
  const shot = () => { shots.push(look(page)); };
  const go = async (next: string, id = orderId) => {
    document.body.innerHTML = '';
    if (old) old.setOrderId(id);
    else (await import('../../../frontend/order_edit/shared/order-id')).erpSetOrderId(id);
    document.body.innerHTML = next;
    return desk.api;
  };
  const desk: Desk = { api: old?.api ?? await openNew(), shot, go };
  const result = await step(desk);
  await nextTurn();
  await vi.runAllTimersAsync();
  shot();
  vi.useRealTimers();
  reset();
  return { result, shots };
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
export async function same(html: string, step: Step, orderId = 7) {
  const before = await run(html, step, orderId, 'old');
  const after = await run(html, step, orderId, 'new');
  expect(after).toEqual(before);
  return { ...after, text: JSON.stringify(after) };
}

export const el = <T extends HTMLElement = HTMLInputElement>(selector: string): T => {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`${selector} 이 없다`);
  return found;
};
export const press = (selector: string) => el(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
export const tell = (selector: string, kind: string) => el(selector).dispatchEvent(new Event(kind, { bubbles: true, cancelable: true }));
export const picture = (name: string, type = 'image/png') => new File(['그림'], name, { type });

/** 파일 칸에 파일을 고른 것처럼 한다. */
export function choose(selector: string, files: File[]): void {
  Object.defineProperty(el(selector), 'files', { configurable: true, value: files });
}

/** 서버 답을 차례대로 준다. 하나만 남으면 그것을 계속 준다. */
export function server(...answers: unknown[]): void {
  const left = [...answers];
  vi.stubGlobal('fetch', async (url: string, options?: RequestInit) => {
    asked.push([url, options?.method ?? 'GET']);
    const next = left.length > 1 ? left.shift() : left[0];
    if (next instanceof Error) throw next;
    return new Response(JSON.stringify(next));
  });
}

interface Sent {
  files: File[];
  onPrepareProgress: (info: object) => void;
  onUploadProgress: (info: object) => void;
  onFileDone: (info: object) => void;
}
type FileAnswer = { success?: boolean; error?: string; data?: { count?: number } } | null;

/** 올리는 스크립트 대신 받은 것을 적고 답을 준다. `hold` 를 주면 그것이 끝날 때까지 기다린다. */
export function uploads(answers: FileAnswer[][], { hold, progress }: { hold?: Promise<void>; progress?: () => void } = {}): void {
  const left = [...answers];
  Reflect.set(window, 'fomsUploadOrderAttachmentsBatch', async ({ files, onPrepareProgress, onUploadProgress, onFileDone, ...rest }: Sent) => {
    asked.push(['올림', files.map((file) => file.name), rest]);
    const results = left.shift();
    progress?.();
    onPrepareProgress({ done: 1, total: files.length });
    progress?.();
    await hold;
    files.forEach((file, i) => { onFileDone({ entry: { originalFile: file }, result: results?.[i] }); });
    onUploadProgress({ done: 1 });
    progress?.();
    return { ok: results?.filter((one) => one?.success).length ?? files.length, results };
  });
}
