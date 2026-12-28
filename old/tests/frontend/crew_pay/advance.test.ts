/** 내역 창의 가불과 고친 기록 글: 옛 조각과 새 조각을 같은 자료로 그려 견준다. */

import { describe, expect, it } from 'vitest';
import { drawAdvances } from '../../../frontend/crew_pay/tab/panel/advance';
import { editedNote, lineEditVerb } from '../../../frontend/crew_pay/tab/panel/edited';
import { dayRange, koreanToday } from '../../../frontend/crew_pay/tab/panel/small-table';
import { settled } from '../support/screen';
import { cut, page } from '../support/server';
import type { Reply } from '../support/server';
import { dayTable, drawnSame, monthOf, postsOf, seenSame, textOfScreen } from './panel-support';
import type { Drawing, Screen, Setup } from './panel-support';
import { bad, fixToday, good, loadOld } from './support';
import { person } from './table-support';

fixToday();

const ENTRIES = '/api/installer-pay/entries';
const OPEN = '.s-ipa-open';
const DATE = '.s-ipa-in--date';
const AMOUNT = '.s-ipa-in--amt';
const MEMO = '.s-ipa-in--memo';
const SAVE = '.s-ipa-box .s-ipa-btn--p';
const CLOSE = '.s-ipa-btns .s-ipa-btn:not(.s-ipa-btn--p)';
const DROP = '.s-ipa-end button';

const drawing: Drawing = {
  old: (functions, tab, who, panel, body) => { functions.advancePanel?.(tab, who, panel, body); },
  now: drawAdvances,
};
const TWO = [{ id: 7, date: '2026-11-05', amount: 100000, memo: '먼저 드림' }, { id: 8, date: '2026-11-30', amount: '50000', memo: '' }];
const setupOf = (extra: object = {}, setup: Partial<Setup> = {}) => (): Setup => ({ data: monthOf(person('가람', extra)), ...setup });
const saved: Record<string, Reply> = { [`POST ${ENTRIES}`]: () => good({ id: 9 }) };

describe('가불 줄과 금액', () => {
  const figures: [string, object][] = [
    ['없음', {}], ['0', { advance_total: 0, advance_carry_in: 0 }], ['음수', { advance_total: -1, advance_carry_in: -5 }],
    ['이번 달', { advance_total: 150000, pay_after_advance: 159440 }], ['지난달만', { advance_carry_in: 30000, pay_after_advance: -3000 }],
    ['둘 다', { advance_total: '1000', advance_carry_in: '2000', pay_after_advance: 0 }], ['남은 돈 모름', { advance_total: 5, pay_after_advance: null }],
  ];
  it.each(figures)('금액 줄: %s', (_name, extra) => drawnSame(drawing, setupOf(extra)));
  it.each([['빈 창', ''], ['날짜 표', dayTable('11/03', '11/05', '11/07')], ['조정 상자만', '<div class="s-ipp-adj">조정</div>']])(
    '줄을 끼우는 자리: %s', (_name, body) => drawnSame(drawing, setupOf({ advances: TWO }, { body })));
  it('마감한 달에는 지우기도 적기도 없다', () => drawnSame(drawing, () => ({ data: monthOf(person('가람', { advances: TWO }), { closed: true }) }), async ({ press }) => {
    await press(OPEN);
  }));
});

describe('가불 적기', () => {
  it.each(['2026-12', '2026-11', '2026-02', '2027-03', ''])('날짜 칸의 범위: %s', (month) => drawnSame(drawing, setupOf({}, { state: { month } }), async ({ press }) => {
    await press(OPEN);
  }));

  const typed: [string, string, string, string][] = [
    ['빈 금액', '2026-11-05', '', ''], ['0', '2026-11-05', '0', ''], ['글', '2026-11-05', '십만', ''], ['날짜 없음', '', '1000', ''],
    ['쉼표', '2026-11-05', '1,200,000', ' 메모 '], ['음수', '2026-11-05', '-5000', ''], ['소수', '2026-11-05', '10.5', ''], ['원을 붙임', '2026-11-05', '3000원', ''],
  ];
  it.each(typed)('저장: %s', (_name, date, amount, memo) => drawnSame(drawing, setupOf({}, { replies: saved }), async ({ press, type, look }) => {
    await press(OPEN);
    type(DATE, date);
    type(AMOUNT, amount);
    type(MEMO, memo);
    look('적음');
    await press(SAVE);
  }));

  it('보내는 값', async () => {
    const seen = await seenSame(drawing, setupOf({}, { replies: saved }), async ({ press, type, look }) => {
      await press(OPEN);
      type(AMOUNT, '1,200,000');
      type(MEMO, ' 먼저 드림 ');
      await press(SAVE);
      await settled();
      look('저장 뒤');
      await press(OPEN);
    });
    expect(postsOf(seen)).toEqual([{
      method: 'POST', path: ENTRIES,
      body: { kind: 'ADVANCE', work_date: '2026-11-30', worker_name: '가람', amount: 1200000, reason: '먼저 드림' },
    }]);
    expect(textOfScreen(seen)).toContain('가불을 적었습니다.');
  });

  const refusals: [string, Reply][] = [
    ['400', () => bad(400, '금액이 틀렸습니다.')], ['409', () => bad(409, '마감한 달입니다.')], ['까닭 없음', () => bad(500, null)],
    ['화면 답', () => page(502)], ['끊김', () => cut],
  ];
  it.each(refusals)('거절: %s', (_name, reply) => drawnSame(drawing, setupOf({}, { replies: { [`POST ${ENTRIES}`]: reply } }), async ({ press, type }) => {
    await press(OPEN);
    type(AMOUNT, '1000');
    await press(SAVE);
  }));

  it('닫았다 열어도, 다시 그려도 쓰던 값이 남고 다른 기사님에게는 가지 않는다', () => {
    const data = () => ({ ...monthOf(person('가람')), people: [person('가람'), person('나루')] });
    return drawnSame(drawing, () => ({ data: data() }), async ({ press, type, look, draw, state }: Screen) => {
      await press(OPEN);
      type(DATE, '2026-11-09');
      type(AMOUNT, '1000');
      await press(CLOSE);
      look('닫음');
      await press(OPEN);
      look('다시 엶');
      draw();
      look('다시 그림');
      state.panelKey = 'key-나루';
      draw();
      look('다른 분');
      state.panelKey = 'key-가람';
      draw();
    });
  });

  it('지우기', async () => {
    const replies = { [`POST ${ENTRIES}/7/void`]: () => good({}), [`POST ${ENTRIES}/8/void`]: () => bad(409, '마감한 달입니다.') };
    const seen = await seenSame(drawing, setupOf({ advances: TWO }, { replies }), async ({ press, look }) => {
      await press(DROP, 1);
      look('거절');
      await press(DROP);
    });
    expect(postsOf(seen).map(({ path, body }) => [path, body])).toEqual([
      [`${ENTRIES}/8/void`, { reason: '가불을 지움' }], [`${ENTRIES}/7/void`, { reason: '가불을 지움' }],
    ]);
  });
});

describe('고친 기록과 날짜 범위', () => {
  const RECORDS = [
    null, undefined, {}, { created_by: ' 김회계 ', created_at: '2026-12-19 14:03', reason: '값이 달라서' }, { created_at: '2026-12-19' },
    { created_by: '이회계', created_at: null }, { created_by: '박회계', created_at: '2026-12-01T09:10:00' }, { created_by: null, created_at: '어제' },
    { created_by: '최회계', created_at: '2026-12-19 14:03' },
  ];
  it('고친 기록 글', () => {
    const old = loadOld();
    const html = (node: unknown): string | null => node instanceof HTMLElement ? node.outerHTML : null;
    const lists = [[], ...RECORDS.map((record) => [record]), RECORDS, [...RECORDS].reverse()];
    for (const list of lists) {
      for (const what of [undefined, '자수 고침']) {
        expect(html(editedNote(list.map((record) => ({ record, what }))))).toBe(html(old.run('editedNote', list.map((rec) => ({ rec, what })))));
      }
    }
    expect(html(editedNote([{ record: RECORDS[3], what: '넣음' }]))).toContain('김회계 · 12/19 14:03 넣음');
  });
  it('무엇을 고쳤는지', () => {
    const old = loadOld();
    for (const line of [{}, { units_overridden: true }, { units_overridden: true, override_mode: 'AMOUNT' }, { units_overridden: true, override_mode: null }]) {
      expect(lineEditVerb(line)).toBe(old.run('lineEditVerb', line));
    }
  });
  it('날짜 범위', () => {
    const old = loadOld();
    for (const month of ['2026-12', '2026-11', '2024-02', '2027-01', '', '2026-1', '12']) {
      const range = old.run('dayRange', month) as { min: string; max: string; start: string } | null;
      expect(dayRange(month)).toEqual(range && { first: range.min, last: range.max });
      expect(range?.start).toBe(range?.max);
    }
    expect(koreanToday()).toBe('2026-12-20');
  });
});
