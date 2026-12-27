/** 옛 규격 계산 스크립트를 돌린 화면과 새 코드 화면을 견주는 도우미. */
import { expect, vi } from 'vitest';
import calcScriptRaw from '../../../static/js/orders/erp-spec-calc.js?raw';
import { nextTurn } from '../support/turn';

const calcScript = calcScriptRaw.replace(/\r\n/g, '\n');

const PAGE_NAMES = ['ErpSpecCalc', 'ErpSpecPicker', 'ERP_SPEC_PICKER_ENABLED', '__erpSpecCalcBound', 'fomsHub'];
const bound: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];

export type Answers = Record<string, unknown>; // 주소 끝 → 답. Error 면 받기 실패.

export const ANSWERS: Answers = {
  '/products': { success: true, products: [
    { id: 7, name: '  라홈 슬라이딩 장 ' }, { id: '8', name: '피닉스바 붙박이' }, { id: 9, name: '푸쉬 수납장' },
    { id: 10, name: '여닫이' }, { id: 11, name: '여닫이' }, { id: 12, name: '' }, null, { id: 'x', name: '숫자 아님' },
  ] },
  '/spec-field-presets': { success: true, spec_field_presets: {
    color: [{ name: '화이트' }, null, { name: '' }, { name: '오크' }], handle: [{ name: '푸쉬' }], misc: 'x',
  } },
  '/categories': { success: true, categories: [
    { name: '내부구성', options: [{ name: '서랍 2단', price: '30000' }, { name: '바지걸이', price: 0 }, null, { price: 5 }, { name: '반품', price: -1000 }] },
    { name: '추가', options: [{ name: '거울', price: 1200000 }, { name: '조명', price: '1,000' }, { name: '서랍 2단', price: 1 }] },
    { options: [{ name: '기타옵션', price: 500 }] }, null, { name: '빈칸' },
  ] },
};

export interface RowValues { [field: string]: string }

const cell = (field: string, value: string, tag = 'textarea') => tag === 'input'
  ? `<input data-erp="${field}" value="${value}">` : `<textarea data-erp="${field}">${value}</textarea>`;

export const rowHtml = (values: RowValues = {}) => '<div class="erp-item-row">'
  + `<div class="erp-spec-row">${cell('spec_width', values.spec_width ?? '', 'input')}</div>`
  + cell('product_name', values.product_name ?? '', 'input')
  + ['color', 'handle', 'internal', 'misc', 'option_detail'].map((f) => cell(f, values[f] ?? '')).join('')
  + cell('price', values.price ?? '', 'input') + '</div>';

export const page = (rows: RowValues[], orderer = '라홈') => `<input id="erp-orderer" value="${orderer}">`
  + `<div id="erp-items">${rows.map(rowHtml).join('')}</div>`;

export let asked: unknown[] = [];
type Given = Record<string, unknown> & {
  onPick?: (value: string | number) => void;
  onConfirm?: (payloads: unknown[]) => void;
};
export let opened: Given[] = [];

export const later = async () => {
  await nextTurn();
  await vi.advanceTimersByTimeAsync(10);
  await nextTurn();
};

export interface Setup {
  answers?: Answers;
  picker?: boolean;
  flag?: unknown;
  loading?: boolean;
}

export interface Calc {
  enhanceItemRow: (row: Element | null, item?: unknown) => void;
  collectPricing: (row: Element | null, obj: Record<string, unknown>) => void;
  refreshForOrderer: (root?: unknown) => void;
}

export interface Tool {
  calc: () => Calc;
  rows: () => HTMLElement[];
  shot: (label: string) => void;
  /** 화면을 갈아 끼우고 스크립트를 다시 싣는다. */
  swap: (html: string) => Promise<void>;
}

function fakes({ answers = ANSWERS, picker = true, flag = true, loading = false }: Setup): void {
  asked = [];
  opened = [];
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  vi.setSystemTime(new Date('2030-01-02T03:04:05Z'));
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((...given: Parameters<EventTarget['addEventListener']>) => {
    bound.push([document, given]);
    // 화면 스크립트는 듣기 자리에 늘 함수를 넘긴다.
    real(given[0], given[1]!, given[2]);
  });
  vi.spyOn(document, 'readyState', 'get').mockReturnValue(loading ? 'loading' : 'interactive');
  vi.spyOn(console, 'warn').mockImplementation((...given) => { asked.push(['경고', String(given[0])]); });
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    asked.push(['요청', url, init]);
    const key = Object.keys(answers).find((end) => url.endsWith(end));
    const answer = key ? answers[key] : null;
    return answer instanceof Error ? Promise.reject(answer) : Promise.resolve({ json: () => Promise.resolve(answer) });
  });
  Reflect.set(window, 'ERP_SPEC_PICKER_ENABLED', flag);
  if (picker) {
    const open = (kind: string) => (options: Given) => {
      const anchor = options.anchor as HTMLElement | undefined;
      asked.push(['창', kind, JSON.parse(JSON.stringify({ ...options, anchor: anchor?.outerHTML }))]);
      opened.push(options);
    };
    Reflect.set(window, 'ErpSpecPicker', { openSingle: open('하나'), openMulti: open('여럿') });
  }
}

async function run(kind: 'old' | 'new', html: string, step: (tool: Tool) => unknown, setup: Setup) {
  fakes(setup);
  document.body.innerHTML = `<main id="page">${html}</main>`;
  const open = async () => {
    if (kind === 'old') { new Function(calcScript)(); return; }
    vi.resetModules();
    (await import('../../../frontend/order_edit/items/calc')).startSpecCalc();
  };
  const shots: unknown[] = [];
  const rows = () => [...document.querySelectorAll<HTMLElement>('.erp-item-row')];
  const shot = (label: string) => {
    const values = [...document.querySelectorAll<HTMLInputElement>('input, textarea')].map((c) => c.value);
    const state = rows().map((r) => Reflect.get(r, '__erpPricing') ?? null);
    const prices = rows().map((r) => {
      const out: Record<string, unknown> = {};
      (Reflect.get(window, 'ErpSpecCalc') as Calc).collectPricing(r, out);
      return out;
    });
    shots.push(structuredClone({ label, html: document.body.innerHTML, values, state, prices, asked }));
  };
  const tool: Tool = {
    calc: () => Reflect.get(window, 'ErpSpecCalc') as Calc,
    rows,
    shot,
    swap: async (next) => {
      document.querySelector('#page')!.innerHTML = next;
      await open();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      await later();
    },
  };
  try {
    await open();
    await open();
    await later();
    shot('실음');
    await step(tool);
    await later();
    shot('끝');
    return { shots, names: Object.keys(tool.calc()) };
  } finally {
    for (const [target, [name, heard, options]] of bound.splice(0)) target.removeEventListener(name, heard!, options);
    vi.clearAllTimers();
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    for (const name of PAGE_NAMES) Reflect.deleteProperty(window, name);
  }
}

export async function same(html: string, step: (tool: Tool) => unknown, setup: Setup = {}) {
  const before = await run('old', html, step, setup);
  const after = await run('new', html, step, setup);
  expect(after).toEqual(before);
  return JSON.stringify(after.shots);
}
