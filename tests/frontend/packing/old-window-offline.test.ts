/** 인터넷이 끊긴 채 포장 창을 쓰면 우리말로 까닭을 알리고, 누른 체크를 줄 색까지 되돌린다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import factoryScript from '../../../static/js/shipment/foms-packing-factory.js?raw';
import factoryViewScript from '../../../static/js/shipment/foms-packing-factory-view.js?raw';
import listScript from '../../../static/js/shipment/foms-packing.js?raw';

const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const ITEMS = [{ key: 'a', label: '몸통', qty: 1, checked: true }, { key: 'b', label: '문짝', qty: 2, checked: false }];
const LIST = { items: ITEMS, total: 2, checked_count: 1 };
const FACTORY = {
  layout: 'factory', items: ITEMS.map((item) => ({ ...item, factory: 1 })), total: 2, checked_count: 1, can_check: [1],
  groups: [{ factory: 1, label: '1공장', total: 2, checked: 1, can_check: true, made: true }],
};
const SHEET = `
<button id="list" data-foms-packing-trigger data-order-id="7">포장</button>
<button id="factory" data-foms-pf-trigger data-order-id="7"><span data-pf-label>패킹</span></button>
<div id="foms-packing-sheet" data-foms-packing-sheet>
  <div class="offcanvas-body">
    <div data-foms-packing-error class="d-none"></div>
    <ul data-foms-packing-list></ul>
  </div>
</div>`;

/** 문서에 건 듣기. 다음 시험의 단추가 두 번 눌리지 않게 끝나면 뗀다. */
const heard: Parameters<typeof document.addEventListener>[] = [];
let online = true;
let answer: unknown;

beforeEach(() => {
  online = true;
  document.body.innerHTML = SHEET;
  vi.stubGlobal('fetch', async () => {
    if (!online) throw new TypeError('Failed to fetch');
    return new Response(JSON.stringify({ success: true, data: answer }));
  });
  for (const mark of ['__FOMS_PACKING_BOUND', '__FOMS_PF_BOUND', 'FomsPackingFactoryView']) vi.stubGlobal(mark, undefined);
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((...args: Parameters<typeof listen>) => {
    heard.push(args);
    listen(...args);
  });
  for (const script of [factoryViewScript, factoryScript, listScript]) new Function(script)();
  spy.mockRestore();
});

afterEach(() => {
  for (const args of heard.splice(0)) document.removeEventListener(...args);
  vi.unstubAllGlobals();
});

async function press(selector: string): Promise<void> {
  document.querySelector<HTMLElement>(selector)?.click();
  await new Promise((resolve) => { setTimeout(resolve, 5); });
}

const box = (selector: string) => document.querySelector<HTMLInputElement>(`${selector} input[type="checkbox"]`);
const isGreen = (selector: string) => document.querySelector(selector)?.classList.contains('foms-packing-row--checked');
const text = (selector: string) => document.querySelector(selector)?.textContent;

it.each([['b', false], ['a', true]])('목록 창에서 %s 줄을 누르면 체크와 줄 색이 함께 되돌아간다', async (key, before) => {
  answer = LIST;
  await press('#list');
  expect([box(`[data-key="${key}"]`)?.checked, isGreen(`[data-key="${key}"]`)]).toEqual([before, before]);
  online = false;
  await press(`[data-key="${key}"] input[type="checkbox"]`);
  expect([box(`[data-key="${key}"]`)?.checked, isGreen(`[data-key="${key}"]`)]).toEqual([before, before]);
  expect(text('[data-foms-packing-error]')).toBe(OFFLINE);
});

it('공장마다 나눈 창에서도 체크가 되돌아가고 우리말로 알린다', async () => {
  answer = FACTORY;
  await press('#factory');
  online = false;
  await press('[data-pf-key="b"] input[type="checkbox"]');
  expect([box('[data-pf-key="b"]')?.checked, isGreen('[data-pf-key="b"]')]).toEqual([false, false]);
  expect(text('[data-pf-error]')).toBe(OFFLINE);
});

it.each([['목록 창', '#list', '[data-key="b"]'], ['공장마다 나눈 창', '#factory', '[data-pf-key="b"]']])(
  '%s에서 답이 오기 전에 같은 줄을 두 번 눌러도 저장된 모습으로 되돌아간다', async (_name, button, row) => {
    answer = button === '#list' ? LIST : FACTORY;
    await press(button);
    online = false;
    box(row)?.click();
    await press(`${row} input[type="checkbox"]`);
    expect([box(row)?.checked, isGreen(row)]).toEqual([false, false]);
  });

it.each([['목록 창', '#list', '[data-foms-packing-error]'], ['공장마다 나눈 창', '#factory', '.foms-pf__err']])(
  '%s을 열 때도 우리말로 알린다', async (_name, button, error) => {
    online = false;
    await press(button);
    expect(text(error)).toBe(OFFLINE);
  });
