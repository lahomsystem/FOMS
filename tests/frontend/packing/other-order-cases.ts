/**
 * 저장을 기다리는 사이 포장 창에서 다른 주문을 열면, 앞 주문의 답은 새 주문의 줄 · 단추 · 적던 글 · 저장 어디에도 섞이지 않는다.
 * 옛 스크립트와 새 스크립트가 같은 시험을 따로 거친다. 답이 오는 때를 시험이 고른다.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

/** 줄 열쇠는 주문이 달라도 같다(`item0_body` · `hardware:1`). 그래서 줄 이름에만 주문 번호를 붙인다. */
function listOf(order: number, isChecked = false): object {
  const items = ['body', 'door'].map((part) => ({ key: `item0_${part}`, label: `${order}번 ${part}`, qty: 1, checked: isChecked }));
  return { items, total: 2, checked_count: isChecked ? 2 : 0 };
}

function factoryOf(order: number, isChecked = false): object {
  const items = [{ key: `sheet:${order}`, label: `${order}번 도면` }, { key: 'hardware:1', label: `${order}번 철물` }];
  return {
    layout: 'factory', items: items.map((item) => ({ ...item, qty: 1, factory: 1, checked: isChecked })), total: 2, checked_count: isChecked ? 2 : 0, can_check: [1],
    groups: [{ factory: 1, label: '1공장', total: 2, checked: isChecked ? 2 : 0, can_check: true, made: true }],
  };
}

const openers = [7, 8].map((order) => `
<button id="list${order}" data-foms-packing-trigger data-order-id="${order}">포장<span data-foms-packing-badge hidden></span></button>
<button id="list${order}day2" data-foms-packing-trigger data-order-id="${order}" data-date="2026-05-04">포장</button>
<button id="factory${order}" data-foms-pf-trigger data-order-id="${order}"><span data-pf-label>패킹</span></button>`).join('');
const PAGE = `${openers}
<div id="foms-packing-sheet" data-foms-packing-sheet tabindex="-1">
  <p data-foms-packing-departed hidden></p>
  <div class="offcanvas-body">
    <div data-foms-packing-error class="d-none"></div>
    <ul data-foms-packing-list></ul>
    <form data-foms-packing-add><input name="label"><input name="qty" value="1"><button type="submit">추가</button></form>
    <button type="button" data-foms-packing-depart disabled><span data-foms-packing-depart-label></span></button>
  </div>
</div>`;

interface Sent {
  url: string;
  body: Record<string, unknown> | null;
  answer(data: object): Promise<void>;
  refuse(): Promise<void>;
}

/** 포장 창의 스크립트를 싣는다. */
let loadScripts: () => unknown = () => undefined;
const heard: Parameters<typeof document.addEventListener>[] = [];
let sent: Sent[] = [];

const settle = () => new Promise((resolve) => { setTimeout(resolve, 5); });

async function start(): Promise<void> {
  sent = [];
  document.body.innerHTML = PAGE;
  // 답은 시험이 고른 때에 온다.
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => new Promise<Response>((resolve) => {
    const reply = (body: object) => { resolve(new Response(JSON.stringify(body))); return settle() as Promise<void>; };
    sent.push({
      url, body: init.body ? JSON.parse(init.body as string) as Record<string, unknown> : null,
      answer: (data) => reply({ success: true, data }), refuse: () => reply({ success: false, error: '못 합니다' }),
    });
  }));
  for (const mark of ['__FOMS_PACKING_BOUND', '__FOMS_PF_BOUND', 'FomsPackingFactoryView', 'FomsPackingFocus']) vi.stubGlobal(mark, undefined);
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((...args: Parameters<typeof listen>) => {
    heard.push(args);
    listen(...args);
  });
  await loadScripts();
  spy.mockRestore();
}

const at = <E extends HTMLElement = HTMLElement>(selector: string) => document.querySelector<E>(selector) as E;
const press = (selector: string) => { at(selector).focus(); at(selector).click(); };
const last = () => sent[sent.length - 1] as Sent;
/** 지금 보이는 창의 글. 공장마다 나눈 창을 쓰는 동안 목록 칸은 CSS 가 숨긴다. */
const sheetText = () => (document.querySelector('.foms-pf') ?? at('#foms-packing-sheet')).textContent;

/** 창을 열고 답까지 받는다. */
async function open(opener: string, data: object): Promise<void> {
  press(opener);
  await last().answer(data);
}

function add(form: string, label: string): void {
  at<HTMLInputElement>(`${form} [name="label"]`).value = label;
  at(form).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
}

const LIST_CHECK = '[data-key="item0_body"] [data-foms-packing-check]';
const FACTORY_CHECK = '[data-pf-key="hardware:1"] [data-pf-check]';
const DEPART = '[data-foms-packing-depart]';
const LIST_ADD = '[data-foms-packing-add]';

export function otherOrderCases(load: () => unknown): void {
  beforeEach(() => {
    loadScripts = load;
    return start();
  });

  afterEach(() => {
    for (const args of heard.splice(0)) document.removeEventListener(...args);
    vi.unstubAllGlobals();
  });

  describe.each([
    ['목록', '#list', LIST_CHECK, listOf, '목록', '#list', listOf],
    ['목록', '#list', LIST_CHECK, listOf, '공장마다 나눈', '#factory', factoryOf],
    ['공장마다 나눈', '#factory', FACTORY_CHECK, factoryOf, '공장마다 나눈', '#factory', factoryOf],
    ['공장마다 나눈', '#factory', FACTORY_CHECK, factoryOf, '목록', '#list', listOf],
  ] as const)('%s 창에서 체크를 저장하는 사이', (_from, opener, check, dataOf, _to, next, nextOf) => {
    it.each(['답', '거절'])(`다른 주문의 ${_to} 창을 열면 늦게 온 %s은 버린다`, async (late) => {
      await open(`${opener}7`, dataOf(7));
      press(check);
      const saving = last();
      await open(`${next}8`, nextOf(8));
      const before = [document.body.innerHTML, sent.length];
      await (late === '답' ? saving.answer({ ...dataOf(7, true), departed_at: '2026-05-03T18:20:00+09:00' }) : saving.refuse());
      expect([document.body.innerHTML, sent.length]).toEqual(before);
      expect(sheetText()).not.toContain('7번');
    });

    it(`다른 주문의 ${_to} 창이 아직 불러오는 중이어도 앞 주문의 줄은 나오지 않는다`, async () => {
      await open(`${opener}7`, dataOf(7));
      press(check);
      const saving = last();
      press(`${next}8`);
      const before = document.body.innerHTML;
      await saving.answer(dataOf(7, true));
      expect(document.body.innerHTML).toBe(before);
    });
  });

  it('목록 창을 불러오는 사이 공장마다 나눈 창을 열면 앞 주문의 출발 보고가 머리에 적히지 않는다', async () => {
    press('#list7');
    const loading = last();
    await open('#factory8', factoryOf(8));
    await loading.answer({ ...listOf(7, true), departed_at: '2026-05-03T18:20:00+09:00' });
    expect(at('[data-foms-packing-departed]').hidden).toBe(true);
  });

  it('같은 주문이라도 다른 날의 목록을 열면 앞 날의 답은 버린다', async () => {
    await open('#list7', listOf(7));
    press(LIST_CHECK);
    const saving = last();
    await open('#list7day2', listOf(72));
    await saving.answer(listOf(71));
    expect(sheetText()).not.toContain('71번');
  });

  it('같은 주문을 닫았다 다시 열면 앞서 보낸 저장의 답도 그린다', async () => {
    await open('#list7', listOf(7));
    press(LIST_CHECK);
    const saving = last();
    press('#list7');
    const loading = last();
    await loading.answer(listOf(7));
    await saving.answer(listOf(7, true));
    expect(at<HTMLInputElement>(LIST_CHECK).checked).toBe(true);
  });

  it.each(['답', '거절'])('다른 주문에 들렀다 돌아왔으면 앞서 보낸 저장의 %s도 그리고, 새로 적던 글은 그대로 둔다', async (late) => {
    await open('#list7', listOf(7));
    add(LIST_ADD, '상판');
    const saving = last();
    await open('#list8', listOf(8));
    await open('#list7', listOf(7));
    const label = at<HTMLInputElement>(`${LIST_ADD} [name="label"]`);
    label.value = '유리';
    await (late === '답' ? saving.answer(listOf(7, true)) : saving.refuse());
    expect(at<HTMLInputElement>(LIST_CHECK).checked).toBe(late === '답');
    expect(at('[data-foms-packing-error]').textContent).toBe(late === '답' ? '' : '못 합니다');
    expect(label.value).toBe('유리');
  });

  it('출발 보고가 늦게 거절돼도 덜 체크한 다른 주문의 출발 단추는 켜지지 않는다', async () => {
    await open('#list7', listOf(7, true));
    press(DEPART);
    press(DEPART);
    const saving = last();
    await open('#list8', listOf(8));
    await saving.refuse();
    expect(at<HTMLButtonElement>(DEPART).disabled).toBe(true);
  });

  it('출발 보고가 거절되기 전에 같은 주문을 다시 열어 체크가 풀린 것을 봤으면 출발 단추는 꺼진 채다', async () => {
    await open('#list7', listOf(7, true));
    press(DEPART);
    press(DEPART);
    const saving = last();
    await open('#list7', listOf(7));
    await saving.refuse();
    expect(at<HTMLButtonElement>(DEPART).disabled).toBe(true);
  });

  it.each(['답', '거절'])('항목을 추가하는 사이 다른 주문을 열면 늦게 온 %s이 새로 적던 글과 추가 단추를 건드리지 않는다', async (late) => {
    await open('#list7', listOf(7));
    add(LIST_ADD, '상판');
    const saving = last();
    await open('#list8', listOf(8));
    const label = at<HTMLInputElement>(`${LIST_ADD} [name="label"]`);
    expect([label.value, at<HTMLButtonElement>(`${LIST_ADD} [type="submit"]`).disabled]).toEqual(['', false]);
    add(LIST_ADD, '유리');
    expect(last().body).toMatchObject({ add: { label: '유리', qty: 1 } });
    const count = sent.length;
    await (late === '답' ? saving.answer(listOf(7)) : saving.refuse());
    expect(label.value).toBe('유리');
    add(LIST_ADD, '유리');  // 8번의 저장은 아직 기다리는 중이라 또 보내지 않는다
    expect(sent).toHaveLength(count);
  });

  it('앞 주문에서 적다 만 항목은 다른 주문에 남지 않고, 같은 주문을 다시 열면 남는다', async () => {
    const label = at<HTMLInputElement>(`${LIST_ADD} [name="label"]`);
    await open('#list7', listOf(7));
    label.value = '상판';
    await open('#list7', listOf(7));
    expect(label.value).toBe('상판');
    await open('#list8', listOf(8));
    expect(label.value).toBe('');
  });

  it.each([['목록', '#list', LIST_CHECK, listOf], ['공장마다 나눈', '#factory', FACTORY_CHECK, factoryOf]] as const)(
    '%s 창은 누구의 줄을 보고 눌렀는지 함께 보낸다', async (_name, opener, check, dataOf) => {
      await open(`${opener}7`, dataOf(7));
      await open(`${opener}8`, dataOf(8));
      press(check);
      expect(last().url).toBe('/api/erp/shipment/packing/8');
      expect(last().body).toMatchObject({ order_id: '8' });
    });

  it('누르고 있는 Enter 는 창 안에서 처음 한 번만 듣고, 창 밖과 다른 글쇠는 그대로 둔다', async () => {
    await open('#list7', listOf(7));
    const passes = (selector: string, key: string, repeat: boolean) => (
      at(selector).dispatchEvent(new KeyboardEvent('keydown', { key, repeat, bubbles: true, cancelable: true })));
    for (const spot of [`${LIST_ADD} [type="submit"]`, `${LIST_ADD} [name="label"]`, DEPART]) {
      expect([passes(spot, 'Enter', false), passes(spot, 'Enter', true)]).toEqual([true, false]);
    }
    expect([passes(`${LIST_ADD} [name="label"]`, 'a', true), passes('#foms-packing-sheet', 'Escape', true), passes('#list7', 'Enter', true)]).toEqual([true, true, true]);
  });
}
