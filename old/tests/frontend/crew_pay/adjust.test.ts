/** 내역 창의 확인 끝 · 돈 드림 · 엑셀 · 알림 · 지난달 조정을 옛것과 견준다. 이름은 모두 지어낸 것이다. */

import { describe, expect, it } from 'vitest';
import { add } from '../../../frontend/crew_pay/tab/dom';
import { adjustBox, excelButton, panelNotices, panelState } from '../../../frontend/crew_pay/tab/panel/adjust';
import type { State } from '../../../frontend/crew_pay/tab/state';
import { monthOf, seenSame, textOfScreen } from './panel-support';
import type { Drawing } from './panel-support';
import { fixToday } from './support';
import { person } from './table-support';

type Piece = Node | null;

const drawing = (isAdmin: boolean): Drawing => ({
  old: (functions, tab, who, _panel, body) => {
    tab.root.setAttribute('data-settlement-ip-admin', isAdmin ? '1' : '0');
    const pieces = [
      ...functions.panelState?.(tab, who) as Piece[], functions.panelExcel?.(who) as Piece,
      ...functions.panelNotices?.(tab, who) as Piece[], functions.adjustBox?.(who) as Piece,
    ];
    add(body, ...pieces);
  },
  now: (tab, who, body) => {
    const viewed = { ...tab, isAdmin };
    add(body, ...panelState(viewed, who), excelButton(who), ...panelNotices(viewed, who), adjustBox(who));
  },
});

interface Case { who?: object; month?: object; isAdmin?: boolean; closeMessage?: State['closeMessage'] }

/** 옛것과 같은지 보고, 그려진 글을 준다. */
async function drawnText({ who = {}, month = {}, isAdmin = false, closeMessage = null }: Case): Promise<string> {
  // 옛 탭은 같은 알림을 closeMsg 에 둔다.
  const state = { closeMessage, closeMsg: closeMessage } as Partial<State>;
  return textOfScreen(await seenSame(drawing(isAdmin), () => ({ data: monthOf(person('가람', who), month), state })));
}

fixToday();

describe('마감 전', () => {
  it.each<[string, object, string]>([
    ['누를 수 있다', {}, '금액을 보고 눌러 주세요.'],
    ['확인 필요가 남았다', { can_check: false }, '확인 필요를 먼저 처리해야 누를 수 있습니다.'],
    ['확인했다', { checked: true, can_check: false }, '확인했습니다.'],
    ['확인한 날이 있다', { checked: true, checked_at: '2026-12-01T16:00:00+00:00' }, '확인했습니다. ('],
    ['확인 뒤 바뀌었다', { check_stale: true }, '확인 뒤 바뀜'],
  ])('%s', async (_name, who, text) => {
    expect(await drawnText({ who })).toContain(text);
  });

  it('서버가 받지 않은 까닭은 그 사람에게만 보인다', async () => {
    expect(await drawnText({ closeMessage: { text: '가람 님 내용이 바뀌었습니다.', bad: true } })).toContain('is-bad');
    expect(await drawnText({ closeMessage: { text: '하늘 님 내용이 바뀌었습니다.', bad: true } })).not.toContain('is-bad');
    expect(await drawnText({ closeMessage: { text: '가람 님 확인했습니다.', bad: false } })).not.toContain('is-bad');
  });
});

describe('마감한 뒤', () => {
  const paid = { paid: true, paid_at: '2026-12-10T16:00:00+00:00', statement_id: 7 };
  it.each<[string, Case, string, boolean]>([
    ['돈 드리기 전', { who: { statement_id: 7 } }, '"돈 드림"', true],
    ['명세가 없으면 단추가 없다', {}, '"돈 드림"', false],
    ['관리자는 되돌린다', { who: paid, isAdmin: true }, '되돌리기', true],
    ['관리자가 아니면 되돌리지 못한다', { who: paid }, '되돌리기', false],
    ['명세가 없으면 되돌리지 못한다', { who: { ...paid, statement_id: null }, isAdmin: true }, '되돌리기', false],
    ['상태로만 드렸다고 와도 같다', { who: { status: 'PAID', statement_id: 7, paid_at: null } }, ' 돈 드림"', true],
  ])('%s', async (_name, setup, text, isShown) => {
    expect((await drawnText({ ...setup, month: { closed: true } })).includes(text)).toBe(isShown);
  });
});

describe('알림과 지난달 조정', () => {
  it('그 사람의 알림만 보인다', async () => {
    const notices = [
      { code: 'UNPAID_DIFF', worker: '가람', month: '2026-10', amount: -5000 }, { code: 'ODD', worker: '하늘', message: '남의 알림' },
      { code: 'NEGATIVE_TOTAL', worker: '가람', month: '2026-11', amount: -30000 },
    ];
    const text = await drawnText({ month: { closing: { notices } } });
    expect(text).toContain('−5,000원 달라졌습니다');
    expect(text).not.toContain('남의 알림');
  });

  it('조정한 줄을 갈래마다 다른 글로 적는다', async () => {
    const line = (kind: string, extra: object = {}): object => ({ kind, source_month: '2026-10', day: '2026-10-07', order_id: 31, before: 1000, after: 4000, amount: 3000, ...extra });
    const adjustments = [
      line('item', { item_name: '붙박이장' }), line('item', { item_name: null }), line('as', { amount: -2000.4 }), line('day', { order_id: null }),
      line('carry', { day: null, before: null, after: null }), line('manual', { amount: 0 }), line('모르는 갈래', { source_month: null }),
    ];
    const text = await drawnText({ who: { adjustments, adjustment: -12000 } });
    for (const part of ['지난달 조정 7줄', ' · 합계 −12,000원', '붙박이장', '"품목"', 'AS 방문', '지난달 남은 금액', '모르는 갈래', '"#31"', '"—"']) expect(text).toContain(part);
  });

  it('조정한 줄이 없으면 상자도 없다', async () => {
    expect(await drawnText({})).not.toContain('지난달 조정');
  });
});
