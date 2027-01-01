/** 포장 창에서 저장한 뒤에도 키보드로 쓰던 자리가 남아 Esc 로 창을 닫을 수 있다. 부트스트랩은 창 안에서 누른 Esc 만 듣는다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import factoryScript from '../../../static/js/shipment/foms-packing-factory.js?raw';
import factoryViewScript from '../../../static/js/shipment/foms-packing-factory-view.js?raw';
import listScript from '../../../static/js/shipment/foms-packing.js?raw';

const ITEMS = [{ key: 'a', label: '몸통', qty: 1, checked: true }, { key: 'b', label: '문짝', qty: 2, checked: true }];
const LIST = { items: ITEMS, total: 2, checked_count: 2 };
const FACTORY = {
  layout: 'factory', items: ITEMS.map((item) => ({ ...item, factory: 1 })), total: 2, checked_count: 2, can_check: [1],
  groups: [{ factory: 1, label: '1공장', total: 2, checked: 2, can_check: true, made: true }],
};
const SHEET = `
<button id="list" data-foms-packing-trigger data-order-id="7">포장</button>
<button id="factory" data-foms-pf-trigger data-order-id="7"><span data-pf-label>패킹</span></button>
<div id="foms-packing-sheet" data-foms-packing-sheet tabindex="-1">
  <div class="offcanvas-body">
    <div data-foms-packing-error class="d-none"></div>
    <ul data-foms-packing-list></ul>
    <template data-foms-packing-issue-template><div>
      <button type="button" class="foms-packing-row__issue-btn" data-foms-packing-issue-toggle>누락 신고</button>
      <div data-foms-packing-issue-chips hidden><button type="button" data-foms-packing-issue-chip="short">수량 부족</button></div>
    </div></template>
    <form data-foms-packing-add><input name="label"><input name="qty" value="1"><button type="submit">추가</button></form>
    <button type="button" data-foms-packing-depart disabled><span data-foms-packing-depart-label></span></button>
  </div>
</div>`;

const heard: Parameters<typeof document.addEventListener>[] = [];
let allowed = true;
let answer: object;

beforeEach(() => {
  allowed = true;
  document.body.innerHTML = SHEET;
  vi.stubGlobal('fetch', async () => new Response(JSON.stringify(allowed ? { success: true, data: answer } : { success: false, error: '못 합니다' })));
  for (const mark of ['__FOMS_PACKING_BOUND', '__FOMS_PF_BOUND', 'FomsPackingFactoryView', 'FomsPackingFocus']) vi.stubGlobal(mark, undefined);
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

const at = (selector: string) => document.querySelector<HTMLElement>(selector);
const settle = () => new Promise((resolve) => { setTimeout(resolve, 5); });

async function press(selector: string): Promise<void> {
  at(selector)?.focus();
  at(selector)?.click();
  await settle();
}

/** 창을 연다. 부트스트랩은 다 열린 창에 초점을 준다. */
async function open(name: string): Promise<void> {
  answer = name === 'list' ? LIST : FACTORY;
  await press(`#${name}`);
  at('#foms-packing-sheet')?.focus();
}

/** 지금 초점에서 누른 Esc 가 창까지 올라오는지. */
function escReaches(): boolean {
  const hear = vi.fn();
  at('#foms-packing-sheet')?.addEventListener('keydown', hear);
  document.activeElement?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  return hear.mock.calls.length === 1;
}

const LIST_B = '#foms-packing-sheet [data-key="b"]';
const FACTORY_B = '#foms-packing-sheet [data-pf-key="b"]';
/** [창, 누르는 것, 저장한 뒤 있을 자리] */
const SPOTS = [
  ['list', `${LIST_B} [data-foms-packing-check]`, `${LIST_B} [data-foms-packing-check]`],
  ['list', `${LIST_B} [data-foms-packing-issue-chip]`, `${LIST_B} [data-foms-packing-issue-toggle]`],
  ['factory', `${FACTORY_B} [data-pf-check]`, `${FACTORY_B} [data-pf-check]`],
  ['factory', `${FACTORY_B} [data-pf-issue="short"]`, `${FACTORY_B} [data-pf-issue-toggle]`],
] as const;

it.each(SPOTS)('%s 창에서 %s 을 눌러 저장하면 같은 줄에 머문다', async (name, pressed, spot) => {
  await open(name);
  await press(pressed);
  expect(document.activeElement).toBe(at(spot));
  expect(escReaches()).toBe(true);
});

it.each([SPOTS[0], SPOTS[2]])('%s 창에서 %s 을 저장하지 못해도 같은 줄에 머문다', async (name, pressed, spot) => {
  await open(name);
  allowed = false;
  await press(pressed);
  expect(document.activeElement).toBe(at(spot));
  expect(escReaches()).toBe(true);
});

it.each([['list', '[data-foms-packing-add]'], ['factory', '[data-pf-add]']])('%s 창에서 항목을 추가한 뒤에도 추가 칸에 머문다', async (name, form) => {
  for (const isAllowed of [true, false]) {
    for (const field of ['[name="label"]', '[type="submit"]']) {
      await open(name);
      allowed = isAllowed;
      const label = at(`${form} [name="label"]`) as HTMLInputElement;
      label.value = '상판';
      at(`${form} ${field}`)?.focus();
      at(form)?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
      expect(escReaches()).toBe(true);
      await settle();
      expect(document.activeElement?.closest(form)).toBe(at(form));
      expect(document.activeElement?.matches(':disabled')).toBe(false);
      allowed = true;
    }
  }
});

it.each([['list', '[data-foms-packing-depart]'], ['factory', '[data-pf-load]']])('%s 창에서 출발을 누르면 창에, 거절되면 단추에 머문다', async (name, button) => {
  await open(name);
  await press(button);
  allowed = false;
  await press(button);
  expect(document.activeElement).toBe(at(button));
  allowed = true;
  answer = name === 'list' ? { ...LIST, departed_at: '2026-05-03T18:20:00+09:00' }
    : { ...FACTORY, groups: [{ ...FACTORY.groups[0], loaded: { at: '2026-05-03T18:20:00+09:00' } }] };
  await press(button);
  at(button)?.click();
  expect(document.activeElement).toBe(at('#foms-packing-sheet'));
  await settle();
  expect(document.activeElement).toBe(at('#foms-packing-sheet'));
});

it('공장 창에서 체크를 저장하는 사이 적던 항목은 지워지지 않는다', async () => {
  await open('factory');
  at(SPOTS[2][1])?.click();
  const label = at('[data-pf-add] [name="label"]') as HTMLInputElement;
  label.focus();
  label.value = '상판 유';
  await settle();
  expect((document.activeElement as HTMLInputElement).value).toBe('상판 유');
  expect(document.activeElement?.closest('[data-pf-add]')).not.toBeNull();
});

it.each(['list', 'factory'])('%s 창에서 저장하는 사이 창 밖으로 옮긴 초점은 빼앗지 않는다', async (name) => {
  await open(name);
  at(name === 'list' ? SPOTS[0][1] : SPOTS[2][1])?.click();
  at('#list')?.focus();
  await settle();
  expect(document.activeElement).toBe(at('#list'));
});
