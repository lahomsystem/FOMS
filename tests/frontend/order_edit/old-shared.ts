/** 옛 주문 공용 스크립트와 새 코드를 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import oldScript from '../../../static/js/orders/erp-order-shared.js?raw';

const loaders = [
  () => import('../../../frontend/order_edit/shared/words'),
  () => import('../../../frontend/order_edit/shared/amounts'),
  () => import('../../../frontend/order_edit/shared/names'),
  () => import('../../../frontend/order_edit/shared/payment-marks'),
  () => import('../../../frontend/order_edit/shared/orderer'),
  () => import('../../../frontend/order_edit/shared/order-id'),
  () => import('../../../frontend/order_edit/shared/notice'),
  () => import('../../../frontend/order_edit/shared/amount-text'),
  () => import('../../../frontend/order_edit/shared/amount-fields'),
  () => import('../../../frontend/order_edit/shared/balance-method'),
  () => import('../../../frontend/order_edit/shared/payment-toggle'),
  () => import('../../../frontend/order_edit/shared/workers'),
] as const;

type Loaded<T> = T extends () => Promise<infer M> ? M : never;
type Together<T> = (T extends unknown ? (one: T) => void : never) extends (all: infer A) => void ? A : never;
type Api = Together<Loaded<(typeof loaders)[number]>>;
export type Step = (api: Api, page: Record<string, unknown>) => unknown;

/** 옛 스크립트가 화면을 붙이기 시작하는 줄. 여기서는 함수만 견주므로 그 앞까지만 돌린다. */
const START = 'window.fomsMountErpOrderSurface = ';
/** 새 코드에만 있는 이름. 옛 스크립트에서 찾지 않는다. */
const NEW_ONLY = ['offerOrderId', 'sendPaymentConfirm', 'putAnsweredPayment'];
export const asked: unknown[] = [];
export const alerts: unknown[] = [];
const startKeys = new Set(Object.getOwnPropertyNames(window));

export async function loadNew(): Promise<Api> {
  vi.resetModules();
  const parts = [];
  for (const load of loaders) parts.push(await load());
  return Object.assign({}, ...parts);
}

/** 옛 스크립트는 제 window 를 따로 준다. 그래야 새 코드가 옛 함수를 집어 쓰지 않는다. */
export function loadOld(names: string[]) {
  const own: Record<string, unknown> = {};
  const page = new Proxy(own, {
    get: (_, key: string) => {
      if (key in own) return own[key];
      return key === 'addEventListener' ? window.addEventListener.bind(window) : Reflect.get(window, key);
    },
  });
  const source = oldScript.replace(/\r\n/g, '\n');
  const head = source.slice(0, source.indexOf(START));
  const cut = (from: string, to: string) => source.slice(source.indexOf(from), source.indexOf(to, source.indexOf(from)) + to.length);
  // 옛 스크립트가 화면을 붙이면서 만들거나 그 자리에서 바로 부르는 함수는 뒤쪽에서 잘라 온다.
  const late = [
    cut('window.erpTogglePayment = async function', '\n};').replace('window.', 'const '),
    ...['bindErpFreeInputTextField', 'bindErpBalanceNoteControls'].map((name) => cut(`(function ${name}()`, '\n    })();').slice(1, -')();'.length)),
  ].join('\n');
  // 새 코드에서 밑줄을 뗀 이름은 옛 스크립트에서 밑줄 붙은 이름으로 찾는다.
  const picks = names.filter((name) => !NEW_ONLY.includes(name)).map((name) => `${name}: typeof ${name} === 'undefined' ? _${name} : ${name}`);
  const api: Api = new Function('window', `${head}\n${late}\nreturn { ${picks.join(', ')} };`)(page);
  return { api, page: own };
}

export function clean(): void {
  for (const key of Object.getOwnPropertyNames(window)) {
    if (!startKeys.has(key)) Reflect.deleteProperty(window, key);
  }
  document.body.innerHTML = '';
  asked.length = 0;
  alerts.length = 0;
  window.alert = (text) => { alerts.push(text); };
}

/** 시험용 화면은 option 의 selected 를 읽지 않으므로 고른 값을 직접 넣는다. */
function draw(html: string): void {
  document.body.innerHTML = html;
  for (const option of document.querySelectorAll<HTMLOptionElement>('option[selected]')) {
    const select = option.closest('select');
    if (select) select.value = option.value;
  }
}

function look() {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')];
  return {
    html: document.body.innerHTML,
    cells: cells.map((cell) => [cell.id, cell.value, cell.checked, cell.disabled]),
    asked: [...asked],
    alerts: [...alerts],
  };
}

async function record(step: Step, api: Api, page: Record<string, unknown>) {
  let result: unknown;
  try {
    result = await step(api, page);
  } catch (error) {
    result = `터짐: ${String(error)}`;
  }
  return { result, ...look() };
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
export async function same(html: string, step: Step) {
  clean();
  const fresh = await loadNew();
  const names = Object.keys(fresh);
  draw(html);
  const old = loadOld(names);
  const before = await record(step, old.api, old.page);
  clean();
  draw(html);
  const after = await record(step, await loadNew(), window as unknown as Record<string, unknown>);
  expect(after).toEqual(before);
  return after;
}

/** 값을 하나씩 넣어 본다. 결과가 모두 같으면 아무것도 가려내지 못한 것이므로 막는다. */
export async function sameEach<T>(values: T[], call: (api: Api, value: T) => unknown) {
  const { result } = await same('', (api) => values.map((value) => call(api, value)));
  if (!Array.isArray(result)) throw new Error(String(result));
  expect(new Set(result.map((one) => JSON.stringify(one))).size).toBeGreaterThan(1);
  return result;
}

export const answer = (body: unknown, status = 200) => vi.fn(async (url: string, options: RequestInit) => {
  asked.push([url, options]);
  return new Response(JSON.stringify(body), { status });
});

/** 시험마다 가짜로 바꿔 둔 것을 되돌린다. */
export function reset(): void {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
}

export const PAY = (type: string) => `<button class="erp-payment-confirm-btn" data-payment-type="${type}" data-confirmed="0"><img class="erp-custom-payment-icon"></button>`;
export const ORDERER = (picked: string, { direct = false, typed = '' } = {}) => `
  <input type="checkbox" id="erp-orderer-direct" ${direct ? 'checked' : ''}>
  <select id="erp-orderer-select"><option value=""></option><option value="라홈" ${picked === '라홈' ? 'selected' : ''}>라홈</option><option value="다른곳" ${picked === '다른곳' ? 'selected' : ''}>다른곳</option></select>
  <input id="erp-orderer" value="${typed}">`;
export const STAGE = (picked: string, options = ['', 'RECEIVED', 'MEASURE', 'DRAWING'], data = '') => `
  <select id="erp-workflow-stage" ${data}>${options.map((one) => `<option value="${one}" ${one === picked ? 'selected' : ''}>${one || '-'}</option>`).join('')}</select>`;
