/** 표 위의 '답을 기다리는 문의' 띠와 이름 옆 알약, 누르면 그 시공비로 가는 일: 옛 화면과 새 화면을 견준다. */

import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { need, settled } from '../support/screen';
import { cut, json } from '../support/server';
import type { Reply, Sent } from '../support/server';
import { MONTH_API, bad, fixToday, good, monthData } from './support';
import type { Opened, Setup } from './support';
import { giveRows } from './detail-support';
import { INQUIRIES, day, expectSame, person } from './table-support';

fixToday();
beforeEach(giveRows);

const PANEL = '[data-settlement-ip-panel]';
const line = (order: number, ref: string, name: string): object => ({
  order_id: order, item_ref: ref, item_name: name, amount: 50000, auto_amount: 50000, customer_name: '손님한', units: 2, units_filled: 2,
});
const ask = (id: number, extra: object = {}): object => ({
  id, month: '2026-11', worker_key: 'key-가람', worker_name: '가람', status: 'OPEN', created_at: `2026-12-16 14:0${id}`,
  reason_label: '자수가 달라요', message: `문의 ${id}`, line_ref: { day: '2026-11-05', order_id: 11, item_ref: 'a', item_name: '붙박이장' }, ...extra,
});
const OTHER = { month: '2026-10', worker_key: 'key-나루', worker_name: '나루', line_ref: { day: '2026-10-09', order_id: 21, item_name: '신발장' } };

/** 11월에는 가람, 10월에는 나루의 시공비가 있다. 문의는 서버처럼 달의 것과 모든 달의 것을 함께 준다. */
function setupOf(asked: object[], replies: Record<string, Reply> = {}) {
  const month: Reply = ({ query }) => good(monthData(query.month === '2026-10'
    ? { month: '2026-10', people: [person('나루', { days: [day('2026-10-09', { lines: [line(21, 'x', '신발장')] })] })] }
    : { people: [person('가람', { days: [day('2026-11-05', { lines: [line(11, 'a', '붙박이장')] })] }), person('하늘')] }));
  const list: Reply = ({ query }) => good({ inquiries: asked.filter((one) => Reflect.get(one, 'month') === query.month), waiting: asked });
  return (extra: Setup = {}) => (): Setup => ({ ...extra, replies: { [`GET ${MONTH_API}`]: month, [`GET ${INQUIRIES}`]: list, ...replies } });
}

const textOf = ({ root }: Opened, selector: string): string[] => [...root.querySelectorAll(selector)].map(({ textContent }) => textContent ?? '');
const band = (opened: Opened): string[] => textOf(opened, '.s-ipw-title, .s-ipw-go');
const pills = (opened: Opened): string[] => textOf(opened, 'tr[data-settlement-ip-row] .s-ipw-pill');
async function press({ root }: Opened, selector: string, at = 0): Promise<void> {
  root.querySelectorAll<HTMLElement>(selector)[at]?.click();
  await settled();
  await new Promise((resolve) => { setTimeout(resolve, 5); });
}
const months = (requests: unknown[]): unknown[] =>
  (requests as Sent[]).filter(({ path }) => path === MONTH_API).map(({ query }) => query.month);

describe('띠와 알약', () => {
  it('기사님 이름을 누르지 않아도 모든 달의 문의가 누구 것인지 보인다', async () => {
    const { seen } = await expectSame(setupOf([ask(1, OTHER), ask(2), ask(3, { line_ref: {}, reason_label: null })])(), (opened) =>
      Promise.resolve([band(opened), pills(opened)]));
    expect(seen).toEqual([
      ['답을 기다리는 문의 3건', '나루 10/09 · 자수가 달라요', '가람 11/05 · 자수가 달라요', '가람 11월 전체'],
      ['문의 2건'], // 나루의 것은 10월이라 11월 표의 이름에는 붙지 않는다.
    ]);
  });
  it.each<[string, Reply]>([['문의 없음', () => good({ inquiries: [], waiting: [] })], ['끊김', () => cut], ['권한 없음', () => bad(403, '볼 수 없습니다.')]])(
    '%s: 띠를 그리지 않는다', async (_name, reply) => {
      const { seen } = await expectSame(setupOf([], { [`GET ${INQUIRIES}`]: reply })(), (opened) => Promise.resolve([band(opened), pills(opened)]));
      expect(seen).toEqual([[], []]);
    });
  it('찾기로 표를 다시 그려도 알약이 하나로 남는다', async () => {
    const { seen } = await expectSame(setupOf([ask(2)])(), async (opened) => {
      const box = need<HTMLInputElement>(opened.root, '[data-settlement-ip-q]');
      box.value = '가람';
      box.dispatchEvent(new Event('input', { bubbles: true }));
      await settled();
      return pills(opened);
    });
    expect(seen).toEqual(['문의 1건']);
  });
});

describe('그 시공비로 가기', () => {
  const scrolled: (string | null | undefined)[] = [];
  beforeEach(() => {
    scrolled.length = 0;
    vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function record(this: Element) { scrolled.push(this.className); });
    return () => { vi.restoreAllMocks(); };
  });
  const shown = (opened: Opened): unknown => ({
    who: need(opened.root, PANEL).getAttribute('aria-hidden') === 'false',
    row: textOf(opened, '.s-ipq-go').map((text) => text.slice(0, 5)), asked: opened.root.querySelector('.is-ask')?.getAttribute('data-inquiry') ?? null,
    toast: need(opened.root, '[data-settlement-ip-toast]').textContent,
  });

  it('같은 달이면 창을 열어 그 줄로 내려간다', async () => {
    const { seen, requests } = await expectSame(setupOf([ask(2)])(), async (opened) => {
      await press(opened, '.s-ipw-go');
      return shown(opened);
    });
    expect(seen).toMatchObject({ row: ['11/05'], asked: '2', toast: '' });
    expect(months(requests)).toHaveLength(1);
    expect(scrolled).toHaveLength(2); // 옛것 한 번, 새것 한 번
    expect(scrolled.every((name) => name?.includes('s-ipq-go'))).toBe(true);
  });
  it('다른 달이면 그 달로 바꾸고 그 줄로 내려간다', async () => {
    const { seen } = await expectSame(setupOf([ask(1, OTHER), ask(2)])(), async (opened) => {
      await press(opened, '.s-ipw-go');
      return [shown(opened), need<HTMLSelectElement>(opened.root, '[data-settlement-ip-month]').value, pills(opened)];
    });
    expect(seen).toMatchObject([{ row: ['10/09'], asked: '1', toast: '' }, '2026-10', ['문의 1건']]);
    expect(scrolled).toHaveLength(2);
  });
  it('다른 날만 보고 있어도 그 달 전체로 바꿔 그 줄로 간다', async () => {
    const { seen } = await expectSame(setupOf([ask(2)])({ search: '?ip_mode=day&ip_month=2026-11&ip_day=2026-11-20' }), async (opened) => {
      await press(opened, '.s-ipw-go');
      return shown(opened);
    });
    expect(seen).toMatchObject({ row: ['11/05'], asked: '2' });
  });
  it('이미 본 문의도 창 안의 단추로 다시 갈 수 있다', async () => {
    const { seen } = await expectSame(setupOf([ask(2), ask(3, { line_ref: { day: '2026-11-30' } })])(), async (opened) => {
      await press(opened, '.s-ipw-go');
      await press(opened, '[data-inquiry="2"] .s-ipq-btns button', 1);
      const first = shown(opened);
      await press(opened, '[data-inquiry="3"] .s-ipq-btns button', 1);
      return [first, shown(opened)];
    });
    expect(scrolled).toHaveLength(6);
    expect(seen).toMatchObject([{ asked: '2', toast: '' }, { row: [], asked: '3', toast: '그날 시공비 줄을 찾지 못해 문의만 보여 드립니다.' }]);
  });
  it('다른 달 문의를 연달아 눌러도 마지막 것을 연다', async () => {
    const { seen } = await expectSame(setupOf([ask(1, OTHER)])(), async (opened) => {
      opened.root.querySelector<HTMLElement>('.s-ipw-go')?.click();
      await press(opened, '.s-ipw-go');
      return shown(opened);
    });
    expect(seen).toMatchObject({ row: ['10/09'], asked: '1', toast: '' });
  });
  it('표를 못 받으면 까닭만 보이고 답 상자는 띄우지 않는다', async () => {
    const { seen } = await expectSame(setupOf([ask(1, OTHER)])(), async (opened) => {
      opened.server.on(`GET ${MONTH_API}`, () => bad(500, '표를 읽지 못했습니다.'));
      await press(opened, '.s-ipw-go');
      return [shown(opened), textOf(opened, '.s-ipw-alone'), textOf(opened, '[data-settlement-ip-empty]')];
    });
    expect(seen).toMatchObject([{ row: [], asked: null, toast: '' }, [], ['표를 읽지 못했습니다.']]);
  });
});

describe('그 달 표에 없는 기사님의 문의', () => {
  const MISSING = ask(1, { ...OTHER, worker_key: 'key-다솜', worker_name: '다솜', line_ref: {} });
  const saved = { [`PUT ${INQUIRIES}/1`]: () => good({ id: 1 }) };
  const BOX = '.s-ipw-alone textarea';
  const write = (opened: Opened, text: string): void => {
    const box = need<HTMLTextAreaElement>(opened.root, BOX);
    box.value = text;
    box.dispatchEvent(new Event('input', { bubbles: true }));
  };

  it('표 위에서 바로 답하고, 답하면 걷힌다', async () => {
    const { seen, requests } = await expectSame(setupOf([MISSING], saved)(), async (opened) => {
      await press(opened, '.s-ipw-go');
      const before = [textOf(opened, '.s-ipw-why'), textOf(opened, '.s-ipw-alone .s-ipq-btns button')];
      write(opened, '확인했습니다');
      opened.server.on(`GET ${INQUIRIES}`, () => good({ inquiries: [], waiting: [] }));
      await press(opened, '.s-ipw-alone .s-ipq-btn--p');
      return [before, textOf(opened, '.s-ipw-alone'), band(opened)];
    });
    expect(seen).toEqual([[['다솜 기사님은 10월 시공 내역이 없어 여기에서 답합니다.'], ['답 보내기', '자수 고치기']], [], []]);
    expect(requests.filter(({ method }) => method === 'PUT').map(({ body }) => body)).toEqual([{ answer: '확인했습니다' }]);
  });
  it('내 할 일이나 알림에서 온 주소로도 열린다', async () => {
    const { seen } = await expectSame(setupOf([MISSING])({ search: '?ip_month=2026-10&ip_open=key-다솜&ip_ask=1' }), (opened) =>
      Promise.resolve(textOf(opened, '.s-ipw-alone [data-inquiry]').length));
    expect(seen).toBe(1);
  });
  it('내역이 하나도 없는 달이어도 열리고, 표를 다시 받아도 적던 글이 남는다', async () => {
    const empty = { [`GET ${MONTH_API}`]: () => good(monthData({ people: [] })) };
    const { seen } = await expectSame(setupOf([MISSING], empty)(), async (opened) => {
      await press(opened, '.s-ipw-go');
      write(opened, '적던 답');
      await press(opened, '[data-settlement-ip-quick="this"]');
      const away = textOf(opened, '.s-ipw-alone');
      await press(opened, '.s-ipw-go');
      return [away, need<HTMLTextAreaElement>(opened.root, BOX).value];
    });
    expect(seen).toEqual([[], '적던 답']);
  });
});

describe('새 문의와 답', () => {
  it('새 문의 알림이 오면 띠를 다시 받고, 다른 알림에는 가만히 있다', async () => {
    const listeners = new Set<(note: object) => void>();
    Reflect.set(window, '__appSocket', {
      on: (_name: string, listener: (note: object) => void) => listeners.add(listener), off: (_name: string, listener: (note: object) => void) => listeners.delete(listener),
    });
    onTestFinished(() => { Reflect.deleteProperty(window, '__appSocket'); });
    const arrive = async (type: string): Promise<void> => { for (const listener of listeners) listener({ notification_type: type }); await settled(); };
    const { seen } = await expectSame(setupOf([])(), async (opened) => {
      opened.server.on(`GET ${INQUIRIES}`, () => good({ inquiries: [ask(2)], waiting: [ask(2)] }));
      await arrive('ORDER_ADDED');
      const before = band(opened);
      await arrive('INSTALLER_PAY_INQUIRY');
      const after = [band(opened), pills(opened)];
      listeners.clear();
      return [before, after];
    });
    expect(seen).toEqual([[], [['답을 기다리는 문의 1건', '가람 11/05 · 자수가 달라요'], ['문의 1건']]]);
  });
  it('답하면 띠와 알약에서 빠지고 내 할 일에도 알린다', async () => {
    let told = 0;
    const count = (): void => { told += 1; };
    document.addEventListener('foms:pay-inquiry-answered', count);
    onTestFinished(() => document.removeEventListener('foms:pay-inquiry-answered', count));
    const { seen } = await expectSame(setupOf([ask(2)], { [`PUT ${INQUIRIES}/2`]: () => json({ success: true, data: { id: 2 }, error: null }) })(), async (opened) => {
      await press(opened, '.s-ipw-go');
      opened.server.on(`GET ${INQUIRIES}`, () => good({ inquiries: [ask(2, { status: 'DONE' })], waiting: [] }));
      const box = need<HTMLTextAreaElement>(opened.root, '[data-inquiry="2"] textarea');
      box.value = '고쳤습니다';
      box.dispatchEvent(new Event('input', { bubbles: true }));
      await press(opened, '[data-inquiry="2"] .s-ipq-btn--p');
      return [band(opened), pills(opened), textOf(opened, '.s-ipq')];
    });
    expect(seen).toEqual([[], [], []]);
    expect(told).toBe(2);
  });
});
