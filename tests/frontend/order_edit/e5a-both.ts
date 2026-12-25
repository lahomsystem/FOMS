/** 옛 품목 목록·규격 창 스크립트를 돌린 화면과 새 코드 화면을 견주는 도우미. */
import { expect, vi } from 'vitest';
import masterScript from '../../../static/js/orders/erp-items-master-detail.js?raw';
import pickerScript from '../../../static/js/orders/erp-spec-picker.js?raw';
import { nextTurn } from '../support/turn';
import { oldParts } from './e3-8-both';

type Call = (...given: unknown[]) => unknown;
type Desk = Record<string, Call>;

const SHARED = ['erpGetItemRows', 'erpIsMobileFormContext', 'erpBindAutosizeTextareas', 'erpFormatMoneyKRW'];
const PAGE_NAMES = ['ErpItemsMasterDetail', 'ErpSpecPicker', '__ERP_ITEMS_MD_BOUND', '__ERP_ITEMS_MD_KEYDOWN',
  '__ERP_ITEMS_MD_HEIGHT_OBS', '__erpSpecPickerBound', 'fomsHub', 'fomsUiZoom', ...SHARED];

export let asked: unknown[] = [];
let phone = false;
/** 휴대폰 폭인지 시험이 바꾼다. */
export const asPhone = (on: boolean) => { phone = on; };
export let rects: Record<string, Partial<DOMRect>> = {};
export const place = (next: Record<string, Partial<DOMRect>>) => { rects = next; };
export let watched: (() => void)[] = [];
const bound: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];

function fakes(loading: boolean, zoom?: number): void {
  // 옛 공통 함수를 꺼낼 때 감시가 모두 풀리므로 맨 먼저 꺼낸다.
  const parts = oldParts(SHARED);
  asked = [];
  phone = false;
  rects = {};
  watched = [];
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'requestAnimationFrame', 'cancelAnimationFrame'] });
  for (const target of [document, window] as EventTarget[]) {
    const real = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((...given: Parameters<EventTarget['addEventListener']>) => {
      bound.push([target, given]);
      real(...given);
    });
  }
  vi.spyOn(document, 'readyState', 'get').mockReturnValue(loading ? 'loading' : 'interactive');
  window.alert = (text) => { asked.push(['알림', text]); };
  window.matchMedia = ((query: string) => ({ matches: phone, media: query })) as typeof window.matchMedia;
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function tall(this: HTMLElement) { return Number(this.dataset.tall ?? 0); });
  vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockReturnValue(90);
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: Element) {
    const key = Object.keys(rects).find((selector) => this.matches(selector));
    return { top: 0, bottom: 0, left: 0, right: 0, width: 0, height: 0, ...(key ? rects[key] : {}) } as DOMRect;
  });
  HTMLElement.prototype.scrollTo = function scrolled(this: HTMLElement, ...given: unknown[]) { asked.push(['굴림', this.id, ...given]); };
  vi.stubGlobal('ResizeObserver', class {
    constructor(seen: () => void) { watched.push(seen); }
    observe(node: Element) { asked.push(['지켜봄', node.className]); }
  });
  for (const [name, value] of Object.entries(parts)) Reflect.set(window, name, value);
  if (zoom !== undefined) Reflect.set(window, 'fomsUiZoom', () => zoom);
}

export const q = <T extends HTMLElement = HTMLInputElement>(selector: string): T => {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`${selector} 이 없다`);
  return found;
};
export const press = (selector: string) => q(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
export const put = (selector: string, value: string, kind = 'input') => { q(selector).value = value; q(selector).dispatchEvent(new Event(kind, { bubbles: true })); };
export const key = (name: string, more: KeyboardEventInit = {}, from: EventTarget = document.body) => {
  const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true, ...more });
  from.dispatchEvent(event);
  asked.push(['자판', name, event.defaultPrevented]);
};
export const later = async () => {
  await nextTurn();
  await vi.advanceTimersByTimeAsync(50);
  await nextTurn();
};

const start = async (kind: 'old' | 'new') => {
  if (kind === 'old') return () => { new Function(masterScript)(); new Function(pickerScript)(); };
  vi.resetModules();
  const { startItemsMaster } = await import('../../../frontend/order_edit/items/master');
  const { startSpecPicker } = await import('../../../frontend/order_edit/items/pick-many');
  return () => { startItemsMaster(); startSpecPicker(); };
};

interface Tool {
  shot: (label: string) => void;
  items: () => Desk;
  picker: () => Desk;
  swap: (html: string) => Promise<void>;
}

async function run(kind: 'old' | 'new', html: string, step: (tool: Tool) => unknown, loading: boolean, zoom?: number) {
  fakes(loading, zoom);
  document.body.className = '';
  document.body.innerHTML = `<main id="page">${html}</main>`;
  const open = await start(kind);
  const shots: unknown[] = [];
  const shot = (label: string) => {
    const cells = [...document.querySelectorAll<HTMLInputElement>('input')].map((cell) => [cell.value, cell.checked]);
    shots.push(structuredClone({ label, html: document.body.innerHTML, body: document.body.className, cells, asked }));
  };
  const tool: Tool = {
    shot,
    items: () => Reflect.get(window, 'ErpItemsMasterDetail') as Desk,
    picker: () => Reflect.get(window, 'ErpSpecPicker') as Desk,
    swap: async (next) => {
      q('#page').innerHTML = next;
      open();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await later();
    },
  };
  try {
    open();
    open();
    await later();
    shot('실음');
    await step(tool);
    await later();
    shot('끝');
    return { shots, items: Object.keys(tool.items()), picker: Object.keys(tool.picker()) };
  } finally {
    for (const [target, [name, heard, options]] of bound.splice(0)) target.removeEventListener(name, heard, options);
    vi.clearAllTimers();
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    for (const name of PAGE_NAMES) Reflect.deleteProperty(window, name);
  }
}

export async function same(html: string, step: (tool: Tool) => unknown, { loading = false, zoom }: { loading?: boolean; zoom?: number } = {}) {
  const before = await run('old', html, step, loading, zoom);
  const after = await run('new', html, step, loading, zoom);
  expect(after).toEqual(before);
  return JSON.stringify(after.shots);
}
