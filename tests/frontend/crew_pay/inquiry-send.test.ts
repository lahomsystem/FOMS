/** 내역 창에서 문의에 답하고 자수를 고치러 가는 일: 옛 조각과 새 조각에 같은 일을 시켜 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { need, settled } from '../support/screen';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { ANSWER, FIX, LIST, PUT, SEND, WORKER, drawing, inquiry, listOf, setupOf } from './inquiry-support';
import { drawnSame, monthOf, seenSame, textOfScreen } from './panel-support';
import type { Seen } from './panel-support';
import { bad, fixToday, good } from './support';
import { person } from './table-support';

fixToday();

const DONE = inquiry(1, { status: 'ANSWERED', answer: '고쳤습니다', answered_by_name: '회계 담당', answered_at: '2026-12-20 09:59' });
const saves = (seen: Seen) => seen.requests.filter(({ method }) => method === 'PUT');
const saved: Record<string, Reply> = { [PUT]: () => good({ id: 1 }) };

describe('답 보내기', () => {
  it.each(['', '  \n '])('빈 답(%j)은 보내지 않고 칸으로 돌아간다', async (value) => {
    const seen = await seenSame(drawing, setupOf([inquiry(1)]), async ({ type, press }) => {
      await settled();
      type(ANSWER, value);
      await press(SEND);
    });
    expect(saves(seen)).toEqual([]);
    expect(textOfScreen(seen)).toContain('답을 적어 주세요.');
    expect(textOfScreen(seen)).toContain('초점 TEXTAREA');
  });
  it('보내면 목록을 다시 받아 답한 모습으로 바꾼다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1), inquiry(2)], { replies: saved }), async ({ type, press, answer }) => {
      await settled();
      type(ANSWER, '  고쳤습니다 ');
      answer(LIST, listOf(DONE, inquiry(2)));
      await press(SEND);
    });
    expect(saves(seen)[0]?.body).toEqual({ answer: '고쳤습니다' });
    expect(textOfScreen(seen)).toContain('기사님 폰으로 답을 보냈습니다.');
    expect(textOfScreen(seen)).toContain('답한 사람 회계 담당 · 오늘 09:59');
  });
  it('보내는 동안 단추를 잠가 두 번 보내지 않는다', async () => {
    let late = delayed();
    const seen = await seenSame(drawing, setupOf([inquiry(1)], { replies: { [PUT]: () => { late = delayed(); return late.reply; } } }), async ({ type, press, look }) => {
      await settled();
      type(ANSWER, '확인했습니다');
      await press(SEND);
      await press(SEND);
      look('보내는 중');
      late.send(good({ id: 1 }));
      await settled();
    });
    expect(saves(seen)).toHaveLength(1);
    expect(textOfScreen(seen, '보내는 중')).toContain('보내는 중입니다…');
    expect(textOfScreen(seen, '보내는 중')).toMatch(/s-ipq-btn--p.* disabled:true/);
  });
  it.each([
    ['끊김', cut], ['오류 화면', page(500)], ['잘못 적음', bad(400, '답이 너무 깁니다.')], ['권한 없음', bad(403, '답할 수 없습니다.')],
    ['없는 문의', bad(404, '문의가 없습니다.')],
  ])('못 보내면 글을 남기고 다시 누를 수 있다: %s', async (_name, answer) => {
    const seen = await seenSame(drawing, setupOf([inquiry(1)], { replies: { [PUT]: () => answer } }), async ({ type, press }) => {
      await settled();
      type(ANSWER, '확인했습니다');
      await press(SEND);
      await press(SEND);
    });
    expect(saves(seen)).toHaveLength(2);
    expect(textOfScreen(seen)).toContain('s-ipq-say is-bad');
    expect(textOfScreen(seen)).toContain('value:확인했습니다');
  });
  it('다른 사람이 먼저 답했으면 그 답을 보인다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1)], { replies: { [PUT]: () => bad(409, '이미 답한 문의입니다.') } }), async ({ type, press, answer }) => {
      await settled();
      type(ANSWER, '늦은 답');
      answer(LIST, listOf(DONE));
      await press(SEND);
    });
    expect(textOfScreen(seen)).toMatch(/s-ipq-anstx.*\n *"고쳤습니다"/);
  });
  it('먼저 온 답을 다시 받지 못해도 글은 남는다', () =>
    drawnSame(drawing, setupOf([inquiry(1)], { replies: { [PUT]: () => bad(409, '이미 답한 문의입니다.') } }), async ({ type, press, answer }) => {
      await settled();
      type(ANSWER, '늦은 답');
      answer(LIST, () => cut);
      await press(SEND);
    }));
  it('답은 저장됐는데 목록을 못 받으면 못 보낸 것처럼 적는다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1)], { replies: saved }), async ({ type, press, answer, draw, look }) => {
      await settled();
      type(ANSWER, '고쳤습니다');
      answer(LIST, () => bad(500, '목록을 읽지 못했습니다.'));
      await press(SEND);
      look('보낸 뒤');
      draw();
      await settled();
    });
    expect(textOfScreen(seen, '보낸 뒤')).toContain('is-bad');
    expect(textOfScreen(seen)).not.toContain('value:고쳤습니다');
  });
});

describe('목록을 받는 중에 답을 보냄', () => {
  it('먼저 보낸 목록 요청의 답을 함께 써서 답하지 않은 모습으로 남는다', async () => {
    let late = delayed();
    const seen = await seenSame(drawing, setupOf([inquiry(1)], { replies: saved }), async ({ type, press, answer, draw }) => {
      await settled();
      vi.setSystemTime(Date.now() + 5000);
      answer(LIST, () => { late = delayed(); return late.reply; });
      draw();
      type(ANSWER, '고쳤습니다');
      await press(SEND);
      late.send(good({ inquiries: [inquiry(1)] }));
      await settled();
    });
    expect(seen.requests.filter(({ method }) => method === 'GET')).toHaveLength(2);
    expect(textOfScreen(seen)).toContain('답 보내기');
  });
});

describe('쓰던 답', () => {
  it('다시 그려도, 다른 기사님을 보고 와도 남는다', async () => {
    const data = monthOf(WORKER, { people: [WORKER, person('나루')] });
    const seen = await seenSame(drawing, setupOf([inquiry(1), inquiry(2)], { data }), async ({ type, draw, state, look }) => {
      await settled();
      type(ANSWER, '쓰던 답');
      type('[data-inquiry="2"] textarea', '둘째 답');
      state.panelKey = 'key-나루';
      draw();
      look('나루');
      state.panelKey = 'key-가람';
      draw();
    });
    expect(textOfScreen(seen)).toContain('value:쓰던 답');
    expect(textOfScreen(seen)).toContain('value:둘째 답');
    expect(textOfScreen(seen, '나루')).not.toContain('쓰던 답');
  });
  it.each([['다른 기사님을 엶', { panelKey: 'key-나루' }], ['창을 닫음', { panelKey: null }], ['달을 바꿈', { month: '2026-12' }]])(
    '보내는 사이 %s', async (_name, change) => {
      const data = monthOf(WORKER, { people: [WORKER, person('나루')] });
      let late = delayed();
      const replies: Record<string, Reply> = { [PUT]: () => { late = delayed(); return late.reply; } };
      await drawnSame(drawing, setupOf([inquiry(1), inquiry(2, { worker_key: 'key-나루' })], { data, replies }), async ({ type, press, state, draw, look }) => {
        await settled();
        type(ANSWER, '고쳤습니다');
        await press(SEND);
        Object.assign(state, change);
        draw();
        look('바꾼 뒤');
        late.send(good({ id: 1 }));
        await settled();
      });
    });
});

describe('자수 고치기', () => {
  const targets: [string, object][] = [
    ['품목까지 맞음', { day: '2026-11-05', order_id: 11, item_ref: 'b', item_name: '신발장' }],
    ['품목 번호가 다름', { day: '2026-11-05', order_id: 11, item_ref: 'z', item_name: '싱크대' }],
    ['주문이 없고 이름만 맞음', { day: '2026-11-05', order_id: 99, item_name: '싱크대' }],
    ['이름만', { day: '2026-11-05', item_name: '싱크대' }],
    ['날짜만, 줄 하나', { day: '2026-11-06' }],
  ];
  it.each(targets)('그 줄의 고치기 창을 연다: %s', async (_name, line_ref) => {
    const seen = await seenSame(drawing, setupOf([inquiry(1, { line_ref })]), async ({ press, root }) => {
      await settled();
      await press(FIX);
      expect(need(root, '[data-settlement-ip-dbackdrop]').hidden).toBe(false);
    });
    expect(textOfScreen(seen)).toContain('가람');
  });
  it.each([
    ['날짜만, 줄 여럿', { day: '2026-11-05' }], ['맞는 이름 없음', { day: '2026-11-06', item_name: '없는 품목' }],
    ['없는 날', { day: '2026-11-20', order_id: 11 }],
  ])('줄을 못 찾으면 누를 수 없다: %s', async (_name, line_ref) => {
    const seen = await seenSame(drawing, setupOf([inquiry(1, { line_ref })]), async ({ press }) => {
      await settled();
      await press(FIX);
    });
    expect(textOfScreen(seen)).toContain('title:이 문의의 시공 줄을 표에서 찾지 못했습니다.');
  });
  it('마감한 달에는 고칠 수 없지만 답은 보낼 수 있다', async () => {
    const data = monthOf(WORKER, { closed: true });
    const seen = await seenSame(drawing, setupOf([inquiry(1)], { data, replies: { [PUT]: () => bad(400, '답할 수 없습니다.') } }), async ({ type, press, look }) => {
      await settled();
      look('처음');
      type(ANSWER, '고쳤습니다');
      await press(SEND);
      await press(FIX);
    });
    expect(textOfScreen(seen, '처음')).toContain('title:마감한 달은 고칠 수 없습니다.');
    expect(saves(seen)).toHaveLength(1);
  });
});
