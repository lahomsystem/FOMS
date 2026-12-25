/** 품목 줄 · 시각 칸을 옛 스크립트와 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import type { OrderItem } from '../../../frontend/order_edit/shared/types';
import oldScript from '../../../static/js/orders/erp-order-shared.js?raw';
import { asked, clean, loadOld } from './old-shared';

const load = {
  parts: () => import('../../../frontend/order_edit/shared/item-row-parts'),
  rows: () => import('../../../frontend/order_edit/shared/item-rows'),
  row: () => import('../../../frontend/order_edit/shared/new-item-row'),
  times: () => import('../../../frontend/order_edit/shared/times'),
  files: () => import('../../../frontend/order_edit/shared/attachments'),
};
type From<K extends keyof typeof load> = Awaited<ReturnType<(typeof load)[K]>>;
export type Api = From<'parts'> & From<'rows'> & From<'row'> & From<'times'> & Pick<From<'files'>, 'erpLoadAttachments'>;

/** 옛 스크립트에는 없는 이름. 날짜 채우기는 큰 함수 속에 있어 따로 잘라 온다. */
const NOT_IN_OLD = ['itemsDesk', 'fillErpDateTime'];
const NOW = new Date(2026, 2, 5, 9, 20);

/** 시계를 멈춘다. 미뤄 둔 일은 시험이 돌릴 때만 돈다. */
export const stopClock = () => vi.useFakeTimers({
  now: NOW, toFake: ['setTimeout', 'clearTimeout', 'requestAnimationFrame', 'cancelAnimationFrame', 'Date'],
});

export async function loadNew(): Promise<Api> {
  vi.resetModules();
  const files = await load.files();
  return {
    ...await load.parts(), ...await load.rows(), ...await load.row(), ...await load.times(),
    erpLoadAttachments: files.erpLoadAttachments,
  };
}

export function oldApi(names: string[]): Api {
  const { api } = loadOld(names.filter((name) => !NOT_IN_OLD.includes(name)));
  const old = Object.assign({} as Api, api);
  const source = oldScript.replace(/\r\n/g, '\n');
  const start = source.indexOf('function fillErpDateTime()');
  const text = source.slice(start, source.indexOf('// 1. 처음 로드 시 시도', start));
  old.fillErpDateTime = new Function('erpFormatHalfHourTime', 'erpSetReceivedTimeControlValue', `${text}\nreturn fillErpDateTime;`)(
    old.erpFormatHalfHourTime, old.erpSetReceivedTimeControlValue,
  );
  return old;
}

/** 지금 화면. 칸에 적힌 값 · 잠김 · 듣고 있는 자리까지 담는다. */
function look() {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')];
  return {
    html: document.body.innerHTML,
    cells: cells.map((cell) => [cell.dataset.erp || cell.id, cell.value, cell.checked, cell.disabled]),
    focused: document.activeElement?.id,
    asked: [...asked],
  };
}

type Step = (api: Api, shot: () => void) => unknown;

export async function run(html: string, step: Step, api: Api) {
  clean();
  document.body.innerHTML = html;
  for (const name of ['warn', 'error'] as const) {
    vi.spyOn(console, name).mockImplementation((...words) => { asked.push([name, ...words.map(String)]); });
  }
  stopClock();
  const shots: unknown[] = [];
  const shot = () => { shots.push(look()); };
  const result = await step(api, shot);
  await vi.runAllTimersAsync();
  shot();
  vi.useRealTimers();
  vi.restoreAllMocks();
  return { result, shots };
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견준다. 화면은 step 이 shot 을 부른 때와 끝났을 때 찍는다. 주문 번호는 불러올 때 읽으므로 먼저 건다. */
export async function same(html: string, step: Step, orderId = 0) {
  const open = () => {
    clean();
    Reflect.set(window, 'ORDER_ID', orderId);
    Reflect.set(window, 'ERP_ORDER_ENABLED', orderId > 0);
  };
  open();
  const fresh = await loadNew();
  open();
  const before = await run(html, step, oldApi(Object.keys(fresh)));
  const after = await run(html, step, fresh);
  expect(after).toEqual(before);
  return after;
}

export const PC = '<div id="erp-items"></div>';
export const MOBILE = `<div class="erp-order-mobile-form">${PC}</div>`;
export const BOTH = [PC, MOBILE];

export const el = (selector: string): HTMLInputElement => {
  const found = document.querySelector<HTMLInputElement>(selector);
  if (!found) throw new Error(`${selector} 이 없다`);
  return found;
};
export const add = (api: Api, item?: OrderItem): HTMLElement => {
  const row = api.erpNewItemRow(item);
  el('#erp-items').appendChild(row);
  return row;
};
export const type = (selector: string, value: string, event = 'input') => {
  const field = el(selector);
  field.value = value;
  field.dispatchEvent(new Event(event, { bubbles: true }));
};
export const paste = (selector: string, text: string | null) => {
  const event = new Event('paste', { bubbles: true, cancelable: true });
  if (text !== null) Object.defineProperty(event, 'clipboardData', { value: { getData: () => text } });
  el(selector).dispatchEvent(event);
  return event.defaultPrevented;
};
export const desk = (active: boolean) => Reflect.set(window, 'ErpItemsMasterDetail', {
  isActive: () => active,
  refresh: () => { asked.push('목록 다시 그리기'); },
  selectItem: (index: number) => { asked.push(['고르기', index]); },
  afterRemove: (index: number) => { asked.push(['지운 뒤', index]); },
});
