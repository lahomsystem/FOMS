/** 날짜로 볼 때의 일 마감 띠 · 요청 · 잠금과 표의 체크 알약이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { need, press, settled } from '../support/screen';
import { cut } from '../support/server';
import type { Reply } from '../support/server';
import { giveRows } from './detail-support';
import { bad, fixToday, good } from './support';
import type { Opened, Setup } from './support';
import { day, expectSame, monthReply, person } from './table-support';

fixToday();

const DAY = '2026-11-05';
const DAYS = '/api/installer-pay/day-closings';
const SEARCH = `?tab=installer-pay&ip_mode=day&ip_month=2026-11&ip_day=${DAY}`;
const CLOSE = '[data-settlement-ip-dayclosebtn]';
const REOPEN = '[data-settlement-ip-act="reopen-day"]';
const at = (name: string): string => `[data-settlement-ip-${name}]`;
const line = (ref: string, by = '', color: number | null = 1): object => ({
  order_id: 31, item_ref: ref, item_name: '붙박이장', units: 4, item_units: 4, amount: 1000, unit_price: 250, checks: [],
  tick: by ? { id: 9, by, at: '2026-11-06 10:00', color, done: true, second: { by: '박회계', at: '2026-11-06 11:00', color: 2 } } : null, tick_stale: null,
});
const PEOPLE = [person('하늘', { days: [day(DAY, { lines: [line('a', '김회계'), line('b')], extras: [{ entry_id: 5, order_id: 31, item_ref: 'a', amount: 10, label: '기타' }] })] })];
const LEFT = { lines: 2, ticked: 1, can_close: false, can_force: true, blocked: ['두 분이 모두 체크하지 않은 줄이 1줄 남아 있습니다.', '확인 필요가 2건 남아 있습니다.'] };
const READY = { lines: 2, ticked: 2, can_close: true, blocked: [], changed: [] };

const setup = (extra: object, replies: Record<string, Reply> = {}) => (): Setup => (
  { search: SEARCH, replies: { ...monthReply({ people: PEOPLE, day_closes: {}, ...extra }), ...replies } });

/** 마감 띠에서 보이는 글과 단추. */
async function band({ root }: Opened): Promise<unknown> {
  const texts = ['progtxt', 'progbar', 'closebadge', 'footmsg', 'closemsg', 'closebtn', 'dayclosebtn', 'toast'].map((name) => {
    const node = need<HTMLButtonElement>(root, at(name));
    return [name, node.textContent, node.hidden, node.disabled];
  });
  return { texts, bar: need(root, at('progbar')).outerHTML };
}

describe('띠', () => {
  it.each([
    ['체크가 남았다', { day_close: { lines: 2, ticked: 1, can_close: false, blocked: ['체크하지 않은 줄이 1줄 남아 있습니다.', '확인 필요가 2건 남아 있습니다.'] } }, '체크하지 않은 줄이 1줄'],
    ['남았지만 강제로 할 수 있다', { day_close: LEFT }, '강제 마감'],
    ['강제로 마감했다', { day_close: READY, day_closes: { [DAY]: { by: '김회계', forced: true } } }, '강제 마감함'],
    ['모두 체크했다', { day_close: READY }, '체크가 모두 끝났습니다'],
    ['거른 화면', { day_close: null }, "'전체'로 두면"],
    ['마감했다', { day_close: READY, day_closes: { [DAY]: { at: '2026-11-06 18:00', by: '김회계' } } }, '일 마감했습니다'],
    ['누가 마감했는지 모른다', { day_close: null, day_closes: { [DAY]: {} } }, '일 마감했습니다'],
    ['마감한 뒤 바뀌었다', { day_close: { ...READY, changed: ['하늘', '나루'] }, day_closes: { [DAY]: { by: '김회계' } } }, '하늘 · 나루'],
    ['다른 날만 마감했다', { day_close: READY, day_closes: { '2026-11-06': { by: '김회계' } } }, '체크가 모두 끝났습니다'],
    ['달을 마감했다', { closed: true, day_close: READY, day_closes: { [DAY]: { by: '김회계' } } }, '마감했습니다. 돈을 드리기 전이면'],
  ])('%s', async (_name, extra, word) => {
    const { seen } = await expectSame(setup(extra), band);
    expect(JSON.stringify(seen)).toContain(word);
  });

  it('달로 보면 일 마감 단추가 없다', async () => {
    const { seen } = await expectSame(setup({ day_close: READY }), async (opened) => {
      const inDay = need(opened.root, CLOSE).hidden;
      await press(opened.root, '[data-settlement-ip-mode="month"]');
      return [inDay, need(opened.root, CLOSE).hidden, await band(opened)];
    });
    expect((seen as unknown[]).slice(0, 2)).toEqual([false, true]);
  });
});

describe('마감과 풀기', () => {
  const replies: [string, Reply][] = [['된다', () => good({ day: DAY })], ['막힌다', () => bad(409, '체크하지 않은 줄이 1줄 남아 있습니다.')], ['끊긴다', () => cut]];
  it.each(replies)('마감: %s', async (_name, reply) => {
    const { requests } = await expectSame(setup({ day_close: READY }, { [`POST ${DAYS}`]: reply }), async (opened) => {
      await press(opened.root, CLOSE);
      await settled();
      return band(opened);
    });
    expect(requests.filter(({ method }) => method === 'POST')).toMatchObject([{ path: DAYS, body: { day: DAY } }]);
  });
  it.each(replies)('강제 마감은 남은 것을 보여 주고 물은 뒤에 보낸다: %s', async (_name, reply) => {
    const { requests, seen } = await expectSame(setup({ day_close: LEFT }, { [`POST ${DAYS}`]: reply }), async (opened) => {
      await press(opened.root, CLOSE);
      const asked = need(opened.root, at('dbackdrop')).textContent;
      await press(opened.root, at('dok'));
      await settled();
      return [asked, await band(opened)];
    });
    expect(String((seen as unknown[])[0])).toContain('확인 필요가 2건');
    expect(requests.filter(({ method }) => method === 'POST')).toMatchObject([{ path: DAYS, body: { day: DAY, force: true } }]);
  });
  it('강제 마감을 취소하면 보내지 않는다', async () => {
    const { requests } = await expectSame(setup({ day_close: LEFT }), async (opened) => {
      await press(opened.root, CLOSE);
      await press(opened.root, at('dcancel'));
      return band(opened);
    });
    expect(requests.filter(({ method }) => method === 'POST')).toEqual([]);
  });
  it.each(replies)('풀기: %s', async (_name, reply) => {
    const closed = { day_close: READY, day_closes: { [DAY]: { by: '김회계' } } };
    const { requests } = await expectSame(setup(closed, { [`POST ${DAYS}/${DAY}/reopen`]: reply }), async (opened) => {
      await press(opened.root, REOPEN);
      await settled();
      return band(opened);
    });
    expect(requests.filter(({ method }) => method === 'POST')).toMatchObject([{ path: `${DAYS}/${DAY}/reopen` }]);
  });
});

it('마감한 날의 줄에는 고치는 단추가 없고 가불은 적을 수 있다', async () => {
  giveRows();
  for (const mode of ['day', 'month']) {
    const search = mode === 'day' ? SEARCH : '?tab=installer-pay&ip_mode=month&ip_month=2026-11';
    const closes = { [DAY]: { by: '김회계' } };
    const { seen } = await expectSame(() => ({ ...setup({ day_close: READY, day_closes: closes })(), search }), async ({ root }) => {
      await press(root, '[data-settlement-ip-open]');
      const buttons = Array.from(root.querySelectorAll<HTMLButtonElement>(`${at('panel')} tr.s-ipp-row button`), (node) => node.textContent);
      const boxes = Array.from(root.querySelectorAll<HTMLInputElement>('.s-ipt-box'), (node) => node.disabled);
      return { buttons, boxes, advance: need<HTMLButtonElement>(root, '.s-ipa-open').disabled };
    });
    expect(seen).toEqual({ buttons: [], boxes: [true, true], advance: false });
  }
});

describe('표의 체크 알약', () => {
  const badge = async ({ root }: Opened): Promise<unknown> => Array.from(root.querySelectorAll('.s-ip-name'), (cell) => cell.innerHTML);
  it.each([
    ['덜 했다', [line('a', '김회계'), line('b')], '체크 1/2'],
    ['하나도 안 했다', [line('a')], '체크 0/1'],
    ['한 사람이 다 했다', [line('a', '김회계'), line('b', '김회계', 3)], '✓ 김회계'],
    ['둘이 나눠 했다', [line('a', '김회계'), line('b', '박회계', null)], '✓ 김회계 · 박회계'],
    ['품목 줄이 없다', [], '하늘'],
  ])('%s', async (_name, lines, word) => {
    const people = [person('하늘', { days: [day(DAY, { lines })] })];
    const { seen } = await expectSame(() => ({ replies: monthReply({ people }) }), badge);
    expect(String(seen)).toContain(word);
    if (!lines.length) expect(String(seen)).not.toContain('체크');
  });
});
