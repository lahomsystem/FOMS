/** 사람별 표와 숫자 칸이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { tablePart } from '../../../frontend/crew_pay/tab/table/part';
import { groupByTax } from '../../../frontend/crew_pay/tab/table/people';
import { manualSum } from '../../../frontend/crew_pay/tab/sums';
import { need, textsOf } from '../support/screen';
import { fixToday, loadOld, monthData, openBoth } from './support';
import { PEOPLE, SUMMARY, day, expectSame, monthReply, person, rowTexts, yearReply } from './table-support';

fixToday();

const OPEN = { people: PEOPLE, summary: SUMMARY };
const w = (...names: string[]): string => names.map((name) => `ip_w=${encodeURIComponent(name)}`).join('&');
const kpis = '[data-settlement-ip-kpis] > *';

describe('달 표', () => {
  it('모두 보이면 서버의 합계를 그대로 쓴다', async () => {
    const { seen } = await expectSame(() => ({ replies: monthReply(OPEN) }), async ({ root }) => [rowTexts(root), textsOf(root, kpis)]);
    const [rows, boxes] = seen as [string[], string[]];
    expect(rows[rows.length - 1]).toBe('전체 (8명)|77.8자|6,000,001|111|-222조정 333|7,777,777|5,555,554');
    expect(rows[0]).toContain('자수(최소 자수 포함)');
    expect(boxes[0]).toContain('7,777,777원');
    expect(boxes[3]).toContain('1,234건');
  });
  it.each([
    ['찾는 글', '?ip_q=%EC%86%90%EB%8B%98'],
    ['찾는 이름', '?ip_q=%20%EA%B0%80%EB%9E%8C%20'],
    ['없는 이름', '?ip_q=zzz'],
    ['고른 사람', `?${w('바다', '하늘')}`],
    ['확인 안 한 사람', '?ip_view=unchecked'],
    ['시공 끝', '?ip_status=done'],
    ['시공 끝에서 고른 사람', `?ip_status=done&${w('바다')}`],
    ['하루', '?ip_mode=day&ip_month=2026-11&ip_day=2026-11-05'],
  ])('%s', async (_name, search) => {
    const { seen } = await expectSame(() => ({ search, replies: monthReply(OPEN) }), async ({ root }) => rowTexts(root));
    expect(seen).not.toHaveLength(0);
    await expectSame(() => ({ search, replies: monthReply({ ...OPEN, closed: true }) }));
  });
  it('합계를 받지 못했으면 보이는 줄을 더한다', async () => {
    for (const summary of [undefined, { checks: 0 }, { groups: null }]) await expectSame(() => ({ replies: monthReply({ people: PEOPLE, summary }) }));
  });
  it('사람마다 지급 방식 하나씩, 최소 자수가 하나뿐일 때', async () => {
    for (const one of PEOPLE) await expectSame(() => ({ replies: monthReply({ people: [one] }) }));
  });
  it('사람이 없을 때', async () => {
    for (const people of [[], null]) await expectSame(() => ({ replies: monthReply({ people, summary: SUMMARY }) }));
  });
});

describe('일 보기에서 그날 시공이 없는 사람', () => {
  const DAY = '2026-11-05';
  const search = `?ip_mode=day&ip_month=2026-11&ip_day=${DAY}`;
  const idle = [person('나루', { days: [] }), person('바다', { days: undefined })];
  const shownIn = (html: string[]): string[] => ['하늘', '가람', '나루', '바다'].filter((name) => html.some((tag) => tag.includes(`data-settlement-ip-row="key-${name}"`)));

  it('표와 사람 수에서 뺀다. 그날 품목을 모두 뺀 사람은 되돌릴 수 있게 남긴다', async () => {
    const cleared = [{ day: DAY, item_name: '협탁', workers: ['가람'], entry_id: 93 }];
    const people = [person('하늘', { days: [day(DAY)] }), person('가람', { days: [], cleared }), ...idle];
    const { html } = await expectSame(() => ({ search, replies: monthReply({ people }) }));
    expect(shownIn(html)).toEqual(['하늘', '가람']);
    expect(html.join('')).toContain('전체 (2명)');
  });
  it('아무도 시공하지 않은 날이면 없다고 알린다', async () => {
    const { html } = await expectSame(() => ({ search, replies: monthReply({ people: idle }) }));
    expect(html.join('')).toContain('이 기간에는 시공 내역이 없습니다.');
  });
  it('달로 보면 그대로 둔다', async () => {
    const { html } = await expectSame(() => ({ replies: monthReply({ people: idle }) }));
    expect(shownIn(html)).toEqual(['나루', '바다']);
  });
});

it.each(['', 'unchecked'])('내역을 연 사람은 숨기지 않고 표시한다: %s', async (view) => {
  const { old, now } = await openBoth();
  const data = monthData(OPEN);
  const grids = [old, now].map(({ tab, opened }) => {
    Object.assign(tab.state, { data, view, panelKey: 'key-하늘', loaded: true });
    if (tab === now.tab) tablePart(now.tab).drawMonth();
    else old.names.run('renderRows', old.tab);
    return need(opened.root, '[data-settlement-ip-grid]');
  });
  expect(grids.map((grid) => grid.querySelectorAll('.is-open').length)).toEqual([1, 1]);
  expect(grids[1]?.innerHTML.replace(/ class=""/g, '')).toBe(grids[0]?.innerHTML.replace(/ class=""/g, ''));
});

describe('마감한 달', () => {
  const people = [
    person('하늘', { paid: true, paid_at: '2026-12-04T16:30:00', statement_id: 11 }),
    person('가람', { status: 'PAID', paid_at: null, statement_id: 12 }),
    person('나루', { statement_id: 13, checked: true, check_stale: true }),
    person('바다', { statement_id: null }),
    person('산들', { paid: true, paid_at: '2026-12-05T01:00:00Z', statement_id: null }),
  ];
  it.each([true, false])('관리자 %s', async (isAdmin) => {
    await expectSame(() => ({ replies: { ...monthReply({ people, closed: true }) }, isAdmin }));
  });
});

describe('알림', () => {
  const notices = [
    { code: 'UNPAID_DIFF', worker: '하늘', month: '2026-10', amount: -3000, reopenable: false },
    { code: 'UNPAID_DIFF', worker: '하늘', month: '2026-10', amount: 3000, reopenable: true },
    { code: 'UNPAID_DIFF', worker: '하늘', month: '', amount: 0 },
    { code: 'UNSURE_DIFF', worker: '하늘', month: '2026-09' },
    { code: 'NEGATIVE_TOTAL', worker: '하늘', amount: -45000 },
    { code: 'ODD', worker: '하늘', message: '서버가 쓴 글' },
    { code: 'ODD', worker: '하늘' },
    { code: 'UNPAID_DIFF', worker: null, month: '2026-10', amount: 1 },
  ];
  it('사람마다 이름 옆에 단다', async () => {
    const { html } = await expectSame(() => ({ replies: monthReply({ people: PEOPLE, closing: { notices } }) }));
    expect(html.join('\n')).toContain('모자란 45,000원은');
  });
  it('이름 없는 알림의 글', async () => {
    const old = loadOld();
    const { noticeText } = await import('../../../frontend/crew_pay/tab/closing/notices');
    for (const notice of [...notices, ...notices.map((one) => ({ ...one, worker: undefined }))]) {
      expect(noticeText(notice)).toBe(old.run('noticeText', notice));
    }
  });
  it('마감을 막는 까닭의 글', async () => {
    const old = loadOld();
    const { blockText } = await import('../../../frontend/crew_pay/tab/closing/notices');
    for (const code of ['NOT_OVER', 'NO_SETTINGS', 'NO_PEOPLE', 'CHECKS_LEFT', 'NOT_CHECKED', 'ODD']) {
      for (const [closing, summary] of [[undefined, undefined], [{ people: 0, checked: 0 }, { checks: 0 }], [{ people: 1200, checked: 1 }, { checks: 1500 }]] as const) {
        for (const message of [undefined, '서버가 쓴 글']) {
          expect(blockText({ code, message }, closing, summary)).toBe(old.run('blockText', { code, message }, { closing, summary }));
        }
      }
    }
  });
});

describe('한 해 표', () => {
  const months = [{ month: '2026-01', closed: true, total: 0 }, { month: '2026-02', closed: false, total: 9000 }, { month: '2026-03', closed: true, total: -5 }];
  const people = [
    { name: '하늘', pay_type: 'VAT_10', total: 100, net: 110, units_filled: 1.26, construction: 50, freight: 7, extras: 1, months: { '2026-01': 100, '2026-02': 0 } },
    { name: '가람', pay_type: 'VAT_10', total: 200, net: null, units_filled: null, months: { '2026-02': -40 } },
    { name: '나루', pay_type: null, total: null, net: 5 },
    { name: '바다', pay_type: 'WITHHOLD_3_3', total: 'x', net: 5, units_filled: 3, months: {} },
  ];
  const summary = { total: 999, net: 888, units_filled: 77.7, construction: 5, freight: 4, extras: null, checks: 3 };
  it.each([
    ['?ip_mode=year&ip_year=2026', { year: 2026, months, people, summary }],
    ['?ip_mode=year&ip_year=2026', { months, people }],
    [`?ip_mode=year&ip_year=2026&${w('하늘', '나루')}`, { year: 2026, months, people, summary }],
    ['?ip_mode=year&ip_year=2026&ip_q=%EA%B0%80&ip_view=unchecked', { year: 2026, months, people, summary }],
    ['?ip_mode=year&ip_year=2026&ip_q=zz', { year: 2026, months, people, summary }],
    ['?ip_mode=year&ip_year=2026', { year: 2026, months: [], people: [], summary: null }],
  ])('%s', async (search, data) => {
    await expectSame(() => ({ search, replies: yearReply(data) }), async ({ root }) => [rowTexts(root), textsOf(root, kpis)]);
  });
  it('달로 돌아오면 원래 머리를 그대로 다시 끼운다', async () => {
    const { openNew } = await import('./support');
    const { root } = await openNew({ replies: monthReply(OPEN) });
    const { tablePart } = await import('../../../frontend/crew_pay/tab/table/part');
    const { createTab } = await import('../../../frontend/crew_pay/tab/state');
    const tab = createTab(root);
    tab.state.data = { people: [] };
    const table = tablePart(tab);
    const head = need(root, '[data-settlement-ip-grid] thead tr');
    const before = head.outerHTML;
    table.drawYear();
    table.drawYear();
    expect(root.querySelectorAll('[data-settlement-ip-grid] thead tr')).toHaveLength(1);
    expect(head.isConnected).toBe(false);
    table.drawMonth();
    expect(need(root, '[data-settlement-ip-grid] thead tr')).toBe(head);
    expect(head.outerHTML.replace(/최소 [^<]*? 포함/, '')).toBe(before.replace(/최소 [^<]*? 포함/, ''));
    expect(need(root, '[data-settlement-ip-grid]').classList.contains('s-ip-grid--year')).toBe(false);
  });
});

describe('셈', () => {
  it('직접 넣은 줄을 더한다', () => {
    const old = loadOld();
    for (const manuals of [undefined, [], [{ units: '1.5', work: null, freight: -5 }, { units: 'x', work: 7 }]]) {
      for (const key of ['units', 'work', 'freight'] as const) expect(manualSum({ manuals }, key)).toBe(old.run('manualSum', { manuals }, key));
    }
  });
  it('이름 차례로 묶는다', () => {
    expect(groupByTax([{ worker: '하' }, { worker: '가' }], () => 'odd')).toEqual([['UNSET', [{ worker: '가' }, { worker: '하' }]]]);
  });
});
