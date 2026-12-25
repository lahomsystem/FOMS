/** 내역 창에 직접 넣은 줄을 보이고 고치고 지운다: 옛 조각과 새 조각을 같은 자료로 그려 견준다. */

import { describe, expect, it } from 'vitest';
import { press, settled } from '../support/screen';
import { cut } from '../support/server';
import type { Reply } from '../support/server';
import {
  CANCEL, DROP_BUTTON, EDIT, EDIT_BUTTON, LINE, LINES, OTHER, SAVE_EDIT, box, drawing, fill, setupOf, withLines, withoutLines,
} from './manual-support';
import { dayTable, drawnSame, monthOf, postsOf, seenSame, textOfScreen } from './panel-support';
import { bad, fixToday, good } from './support';
import { day, person } from './table-support';

fixToday();

const OK = '[data-settlement-ip-dok]';

describe('넣은 줄', () => {
  it.each([['빈 창', ''], ['날짜 표', dayTable('11/03', '11/05', '11/07')]])('그리는 자리: %s', (_name, body) => drawnSame(drawing, setupOf(withLines, { body })));
  it('마감한 달에는 넣은 줄만 보인다', () => drawnSame(drawing, setupOf(() => withLines({ closed: true }))));
  it('마감한 달에 넣은 줄도 없으면 아무것도 그리지 않는다', async () => {
    const seen = await seenSame(drawing, setupOf(() => withoutLines({ closed: true })));
    expect(textOfScreen(seen)).not.toContain('TABLE');
  });
  it('값이 비거나 모양이 다른 줄', () => drawnSame(drawing, setupOf(() => monthOf(person('가람', {
    days: [day('2026-11-05', { manuals: [
      {}, { id: null, order_id: 0, units: 'x', work: null }, { ...LINE, id: 0, units: '3.256', freight: '500', work: '1000.5' },
      { ...LINE, id: 5, units: -1, work: -20000, freight: -300, total: -20300, record: null },
    ] }), day('2026-11-06', { manuals: null })],
  })))));
  it('날이 하나도 없는 분', () => drawnSame(drawing, setupOf(() => monthOf(person('가람', { days: undefined })))));
});

describe('고치기', () => {
  it('누르면 그 자리에서 입력 줄로 바뀌고, 취소하면 돌아온다', () => drawnSame(drawing, setupOf(withLines), async ({ press: click, look }) => {
    await click(EDIT_BUTTON);
    look('고치는 중');
    await click(CANCEL);
    look('취소');
    await click(EDIT_BUTTON, 1);
  }));

  it('고친 값과 고치는 줄의 번호를 보낸다', async () => {
    const seen = await seenSame(drawing, setupOf(withLines), async (screen) => {
      await screen.press(EDIT_BUTTON);
      fill(screen, { work: '0', units: '', freight: '5,000', date: '2026-11-08', item: ' 싱크대 ' }, EDIT);
      await screen.press(SAVE_EDIT);
    });
    expect(postsOf(seen)).toEqual([{
      method: 'POST', path: LINES,
      body: { work_date: '2026-11-08', worker_name: '가람', order_id: 1201, item_name: '싱크대', units: 0, work_amount: 0, freight_amount: 5000, replaces: 31 },
    }]);
    expect(seen.requests.filter(({ path }) => path.includes('/order/'))).toEqual([]);
    expect(textOfScreen(seen)).toContain('11/08(일) 줄을 고쳤습니다.');
  });

  const stored: [string, object, object | null][] = [
    ['0', { units: 0, work: 0, freight: 0 }, { units: 0, work_amount: 0, freight_amount: 0 }],
    ['음수 자수', { units: -1.5 }, null], ['음수 시공비', { work: -20000 }, null], ['음수 운임', { freight: -300 }, null],
    ['빈 자수와 운임', { units: '', freight: '' }, { units: 0, freight_amount: 0 }],
    ['빈 시공비', { work: '' }, null], ['틀린 자수', { units: 'x' }, null], ['틀린 시공비', { work: '10.5' }, null], ['틀린 운임', { freight: null }, null],
  ];
  it.each(stored)('저장돼 있던 값을 손대지 않고 저장: %s', async (_name, extra, body) => {
    const line = { ...LINE, ...extra };
    const seen = await seenSame(drawing, setupOf(() => monthOf(person('가람', { days: [day('2026-11-05', { manuals: [line] })] }))), async ({ press: click }) => {
      await click(EDIT_BUTTON);
      await click(SAVE_EDIT);
    });
    expect(postsOf(seen).map((post) => post.body)).toEqual(body ? [expect.objectContaining({ ...body, replaces: 31 })] : []);
  });

  it('제품이 빈 줄은 저장하지 않는다', () => drawnSame(drawing, setupOf(withLines), async ({ press: click }) => {
    await click(EDIT_BUTTON, 1);
    await click(SAVE_EDIT);
  }));

  it('주문 번호를 바꾸면 다시 찾는다', () => drawnSame(drawing, setupOf(withLines), async (screen) => {
    await screen.press(EDIT_BUTTON);
    fill(screen, { order: '1300' }, EDIT);
    screen.look('찾기 전');
    await screen.press(SAVE_EDIT);
  }));

  it('고치던 줄을 남이 지웠으면 그만둔다', () => drawnSame(drawing, setupOf(withLines), async ({ press: click, state, draw, look }) => {
    const kept = structuredClone(state.data);
    await click(EDIT_BUTTON);
    state.data = structuredClone(kept);
    state.data?.people?.[0]?.days?.[0]?.manuals?.shift();
    draw();
    look('사라짐');
    state.data = kept;
    draw();
  }));

  it('남이 먼저 고쳤으면 다시 받고, 쓰던 값은 남긴다', () => drawnSame(drawing, setupOf(withLines, {
    replies: { [`POST ${LINES}`]: () => bad(409, '다른 사람이 먼저 고쳤습니다.') },
  }), async (screen) => {
    await screen.press(EDIT_BUTTON);
    fill(screen, { work: '99' }, EDIT);
    await screen.press(SAVE_EDIT);
  }));

  it('다시 받는 사이 마감된 달이면 입력 줄이 사라진다', () => drawnSame(drawing, setupOf(withLines, {
    replies: { [`POST ${LINES}`]: () => bad(409, '마감한 달입니다.') },
  }), async (screen) => {
    await screen.press(EDIT_BUTTON);
    screen.setData(withLines({ closed: true }));
    await screen.press(SAVE_EDIT);
  }));

  it('넣는 줄과 고치는 줄의 값은 섞이지 않는다', () => drawnSame(drawing, setupOf(withLines), async (screen) => {
    fill(screen, { item: '새 제품', work: '7' });
    await screen.press(EDIT_BUTTON);
    fill(screen, { work: '8' }, EDIT);
    screen.draw();
  }));
});

describe('지우기', () => {
  const VOID = `POST ${LINES}/31/void`;
  it('묻는 글과 보내는 값', async () => {
    const seen = await seenSame(drawing, setupOf(withLines, { replies: { [VOID]: () => good({}) } }), async ({ press: click, look, setData }) => {
      await click(DROP_BUTTON);
      look('묻는 창');
      setData(monthOf(person('가람', { days: [day('2026-11-05', { manuals: [OTHER] })] })));
      await click(OK);
    });
    const asked = textOfScreen(seen, '묻는 창');
    expect(asked).toContain('이 줄을 지우면 160,000원이 합계에서 빠집니다. 지울까요?');
    expect(asked).toContain('11/05(목)');
    expect(asked).toContain(' · #1201 · 붙박이장');
    expect(postsOf(seen)).toEqual([{ method: 'POST', path: `${LINES}/31/void`, body: {} }]);
    expect(textOfScreen(seen)).toContain('직접 넣은 줄을 지웠습니다.');
  });
  it('그만두면 보내지 않는다', async () => {
    const seen = await seenSame(drawing, setupOf(withLines), async ({ press: click, root }) => {
      await click(DROP_BUTTON, 1);
      await press(root, '[data-settlement-ip-dcancel]');
    });
    expect(postsOf(seen)).toEqual([]);
  });
  const refusals: [string, Reply][] = [
    ['403', () => bad(403, '권한이 없습니다.')], ['404', () => bad(404, '이미 지운 줄입니다.')], ['409', () => bad(409, '마감한 달입니다.')], ['끊김', () => cut],
  ];
  it.each(refusals)('거절: %s', (_name, reply) => drawnSame(drawing, setupOf(withLines, { replies: { [VOID]: reply } }), async ({ press: click }) => {
    await click(DROP_BUTTON);
    await click(OK);
    await settled();
  }));
});

describe('날짜 칸', () => {
  it.each(['2026-12', '2026-11', '2026-02', '2027-03', ''])('고를 수 있는 날: %s', (month) => drawnSame(drawing, setupOf(withoutLines, { state: { month } })));
  it('날짜로 보면 그날이 골라져 있고, 보는 날마다 쓰던 값이 따로다', () => drawnSame(drawing, setupOf(withoutLines, { state: { mode: 'day', day: '2026-11-05' } }), ({ type, state, draw, look }) => {
    type(box('item'), '쓰던 것');
    state.day = '2026-11-06';
    draw();
    look('다른 날');
    state.mode = 'month';
    draw();
    look('한 달');
    state.mode = 'day';
    state.day = '2026-11-05';
    draw();
  }));
  it('범위 밖의 날은 맨 끝에 더해 보인다', async () => {
    const seen = await seenSame(drawing, setupOf(withoutLines, { state: { mode: 'day', day: '2026-10-31' } }));
    expect(textOfScreen(seen)).toContain('10/31(토)');
  });
});
