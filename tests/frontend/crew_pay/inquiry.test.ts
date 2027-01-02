/** 내역 창의 기사님 문의가 보이는 자리와 모양: 옛 조각과 새 조각을 같은 자료로 그려 견준다. */

import { beforeEach, describe, expect, it, vi } from 'vitest';
import { settled } from '../support/screen';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { LIST, TABLE, WORKER, drawing, inquiry, listOf, setupOf } from './inquiry-support';
import { drawnSame, monthOf, seenSame, textOfScreen } from './panel-support';
import { bad, fixToday, good } from './support';
import { person } from './table-support';

fixToday();

const reads = (seen: { requests: { method: string }[] }): number => seen.requests.filter(({ method }) => method === 'GET').length;
const past = (milliseconds: number): void => { vi.setSystemTime(Date.now() + milliseconds); };

describe('상자를 두는 자리', () => {
  const targets: [string, object | null | undefined][] = [
    ['품목까지 맞음', { day: '2026-11-05', order_id: 11, item_ref: 'b', item_name: '신발장' }],
    ['주문만', { day: '2026-11-05', order_id: 12 }],
    ['주문은 맞고 이름은 없음', { day: '2026-11-05', order_id: 11, item_ref: 'z', item_name: '없는 품목' }],
    ['주문이 표에 없고 이름은 있음', { day: '2026-11-05', order_id: 99, item_name: '싱크대' }],
    ['번호 앞부분만 같음', { day: '2026-11-05', order_id: 1 }],
    ['이름만', { day: '2026-11-05', item_name: '신발장' }],
    ['날짜만, 줄 여럿', { day: '2026-11-05' }],
    ['날짜만, 줄 하나', { day: '2026-11-06' }],
    ['다른 날의 주문', { day: '2026-11-06', order_id: 11 }],
    ['표에 없는 날', { day: '2026-11-20', order_id: 11 }],
    ['날짜 없음', { order_id: 11 }],
    ['빈 값', {}], ['null', null], ['칸 없음', undefined],
  ];
  it.each(targets)('%s', (_name, line_ref) => drawnSame(drawing, setupOf([inquiry(1, { line_ref })])));

  it('한 줄에 여럿이면 먼저 온 것부터, 못 찾은 것은 표 위에', async () => {
    const lost = { line_ref: { day: '2026-11-30' } };
    const seen = await seenSame(drawing, setupOf([inquiry(3), inquiry(1), inquiry(5, lost), inquiry(4, lost), inquiry(2, { created_at: '2026-12-16 14:01' })]));
    const order = [...textOfScreen(seen).matchAll(/data-inquiry=(\d)/g)].map(([, id]) => id);
    expect(order).toEqual(['4', '5', '1', '2', '3']);
  });
  it.each([['표 없음', ''], ['몸통 없는 표', '<table class="s-ipp-det"></table>'], ['줄 없는 표', '<table class="s-ipp-det"><tbody></tbody></table>']])(
    '%s', (_name, body) => drawnSame(drawing, setupOf([inquiry(1), inquiry(2)], { body })));
});

describe('무엇을 물었는지', () => {
  const asked: [string, object, string][] = [
    ['주문한 줄', { customer_name: '한가람', line_ref: { day: '2026-11-05', order_id: 11, item_name: '붙박이장', amount: 84000 } }, '11/05 (목) · #11 한가람 고객님 · 붙박이장 · 84,000원'],
    ['표에 없는 날의 주문', { customer_name: '한가람', line_ref: { day: '2026-11-20', order_id: 77, item_name: '파우더장', amount: 0 } }, '11/20 (금) · #77 한가람 고객님 · 파우더장 · 0원'],
    ['고객 이름을 모름', { customer_name: '', line_ref: { day: '2026-11-05', order_id: 11 } }, '11/05 (목) · #11'],
    ['주문이 없는 운임', { line_ref: { day: '2026-11-05', item_name: '운임', amount: 60000 } }, '11/05 (목) · 운임 · 60,000원'],
    ['달 전체', { line_ref: {} }, '월 전체'],
  ];
  it.each(asked)('%s', async (_name, extra, text) => {
    const seen = await seenSame(drawing, setupOf([inquiry(1, extra)]));
    const plain = [...textOfScreen(seen).matchAll(/^\s*"(.*)"$/gm)].map(([, words]) => words).join('');
    expect(plain).toContain(text);
  });
});

describe('상자의 글', () => {
  const done = { status: 'DONE' };
  const cases: [string, object][] = [
    ['오늘 보냄', { created_at: '2026-12-20 08:01' }], ['어제 보냄', { created_at: '2026-12-19 23:59' }],
    ['때 없음', { created_at: null }], ['때가 이상함', { created_at: '어제' }], ['까닭과 글 없음', { reason_label: null, message: '' }],
    ['꺾쇠가 든 글', { message: '<b>굵게</b> & "따옴표"' }],
  ];
  it.each(cases)('%s', (_name, extra) => drawnSame(drawing, setupOf([inquiry(1, extra)])));
  it('답한 문의는 보이지 않는다', async () => {
    const both = await seenSame(drawing, setupOf([inquiry(1, done), inquiry(2)]));
    expect(textOfScreen(both)).toContain('답을 기다리는 문의 1건');
    expect(textOfScreen(both)).not.toContain('data-inquiry=1');
    expect(textOfScreen(await seenSame(drawing, setupOf([inquiry(1, done)])))).not.toContain('s-ipq');
  });
  it('남의 문의만 있거나 하나도 없으면 아무것도 그리지 않는다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1, { worker_key: 'key-나루' })]));
    expect(textOfScreen(seen)).not.toContain('s-ipq');
    await drawnSame(drawing, setupOf([]));
    await drawnSame(drawing, setupOf([], { replies: { [LIST]: () => good({}) } }));
  });
  it.each([
    ['phone', { phone: '010-0000-0001' }], ['worker_phone', { worker_phone: '010 0000 0002' }], ['tel', { tel: '+82-10-0000-0003' }],
    ['짧은 번호', { phone: '000-0001' }], ['숫자가 아님', { phone: '없음' }], ['빈 칸 다음', { phone: '', tel: 1000000004 }],
  ])('전화 단추: %s', (_name, extra) => drawnSame(drawing, setupOf([inquiry(1)], { data: monthOf({ ...WORKER, ...extra }) })));
});

describe('받아 오기', () => {
  it('5초 안에는 다시 받지 않고, 5초가 지나면 다시 받는다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1)]), async ({ draw, look, answer }) => {
      await settled();
      past(4999);
      draw();
      await settled();
      look('5초 안');
      answer(LIST, listOf(inquiry(1), inquiry(2)));
      past(1);
      draw();
      look('받는 중');
      await settled();
    });
    expect(reads(seen)).toBe(2);
    expect(textOfScreen(seen, '받는 중')).toContain('답을 기다리는 문의 1건');
    expect(textOfScreen(seen)).toContain('답을 기다리는 문의 2건');
  });
  it.each([['끊김', cut], ['오류 화면', page(500)], ['거절', bad(403, '볼 수 없습니다.')]])('못 받으면 창을 그대로 둔다: %s', (_name, answer) =>
    drawnSame(drawing, setupOf([], { replies: { [LIST]: () => answer } })));
  it('받는 사이 다른 기사님을 열면 늦은 답은 새로 연 창에만 쓴다', async () => {
    const data = monthOf(WORKER, { people: [WORKER, person('나루')] });
    let late = delayed();
    const reply: Reply = () => { late = delayed(); return late.reply; };
    const seen = await seenSame(drawing, setupOf([], { data, replies: { [LIST]: reply } }), async ({ draw, state, look }) => {
      state.panelKey = 'key-나루';
      draw();
      late.send(good({ inquiries: [inquiry(1), inquiry(2, { worker_key: 'key-나루' })] }));
      await settled();
      look('나루');
    });
    expect(reads(seen)).toBe(1);
    expect(textOfScreen(seen, '나루')).toContain('답을 기다리는 문의 1건');
    expect(textOfScreen(seen, '나루')).not.toContain('data-inquiry=1');
  });
  it('앞서 연 기사님의 늦은 답은 새로 연 기사님의 달과 알림을 건드리지 않는다', async () => {
    const data = monthOf(WORKER, { people: [WORKER, person('나루')] });
    const late: ReturnType<typeof delayed>[] = [];
    const reply: Reply = () => {
      const next = delayed();
      late.push(next);
      return next.reply;
    };
    const theirs = { worker_key: 'key-나루' };
    const seen = await seenSame(drawing, setupOf([], { data, state: { askId: 2 }, replies: { [LIST]: reply } }), async ({ draw, state }) => {
      Object.assign(state, { panelKey: 'key-나루', month: '2026-12' });
      draw();
      const [first, second] = late.splice(0);
      second?.send(good({ inquiries: [inquiry(2, theirs)] }));
      await settled();
      first?.send(good({ inquiries: [inquiry(2, theirs), inquiry(3, theirs)] }));
      await settled();
      expect(state.askId).toBe(2);
    });
    expect(textOfScreen(seen)).toContain('답을 기다리는 문의 1건');
    expect(textOfScreen(seen)).toContain('is-ask');
  });
  it('받는 사이 창을 닫거나 그 기사님이 자료에서 빠지면 그리지 않는다', async () => {
    for (const change of [{ panelKey: null }, { data: null }]) {
      let late = delayed();
      const reply: Reply = () => { late = delayed(); return late.reply; };
      const seen = await seenSame(drawing, setupOf([], { replies: { [LIST]: reply } }), async ({ state }) => {
        Object.assign(state, change);
        late.send(good({ inquiries: [inquiry(1)] }));
        await settled();
      });
      expect(textOfScreen(seen)).not.toContain('s-ipq');
    }
  });
  it('달을 바꾸면 5초 안이어도 그 달 것을 받는다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1)]), async ({ draw, state, look, answer }) => {
      await settled();
      state.month = '2026-12';
      answer(LIST, listOf(inquiry(2)));
      draw();
      look('바꾼 직후');
      await settled();
    });
    expect(reads(seen)).toBe(2);
    expect(textOfScreen(seen, '바꾼 직후')).not.toContain('data-inquiry');
  });
  it('같은 기사님을 연 채 달을 바꾸면 앞 달의 늦은 답이 나중에 와도 그린다', async () => {
    const late: ReturnType<typeof delayed>[] = [];
    const reply: Reply = () => {
      const next = delayed();
      late.push(next);
      return next.reply;
    };
    const seen = await seenSame(drawing, setupOf([], { replies: { [LIST]: reply } }), async ({ draw, state }) => {
      state.month = '2026-12';
      draw();
      const [november, december] = late.splice(0);
      december?.send(good({ inquiries: [inquiry(2)] }));
      await settled();
      november?.send(good({ inquiries: [inquiry(1)] }));
      await settled();
    });
    expect(textOfScreen(seen)).toContain('data-inquiry=1');
  });
});

describe('알림에서 온 문의', () => {
  const scrolled: string[] = [];
  beforeEach(() => {
    scrolled.length = 0;
    vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function record(this: Element, how) {
      scrolled.push(`${this.getAttribute('data-inquiry') ?? this.querySelector('b')?.textContent} ${JSON.stringify(how)}`);
    });
    return () => { vi.restoreAllMocks(); };
  });
  const wait = () => new Promise((resolve) => { setTimeout(resolve, 5); });

  it('그 줄과 상자를 눈에 띄게 하고 한 번만 내려간다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1), inquiry(2)], { state: { askId: 2 } }), async ({ draw }) => {
      await settled();
      await wait();
      draw();
      await wait();
    });
    expect(textOfScreen(seen)).toContain('s-ipq is-ask');
    expect(scrolled).toEqual(['11/05 {"block":"center"}', '11/05 {"block":"center"}']); // 옛것 한 번, 새것 한 번
  });
  it('내려가기 전에 다시 그리면 새 줄로 내려간다', async () => {
    await drawnSame(drawing, setupOf([inquiry(1)], { state: { askId: 1 }, body: TABLE }), async ({ draw, look }) => {
      await settled();
      draw();
      await wait();
      look('내려간 뒤');
    });
    expect(scrolled).toHaveLength(2);
  });
  it('다른 기사님의 문의면 잊는다', async () => {
    const asked: unknown[] = [];
    await drawnSame(drawing, setupOf([inquiry(1), inquiry(2, { worker_key: 'key-나루' })], { state: { askId: 2 } }), async ({ state, draw }) => {
      await settled();
      asked.push(state.askId);
      state.askId = 2;
      draw();
      asked.push(state.askId);
      state.askId = 77;
      draw();
      await wait();
      asked.push(state.askId);
    });
    expect(asked).toEqual([null, null, 77, null, null, 77]);
    expect(scrolled).toEqual([]);
  });
  it('줄을 못 찾은 문의면 상자로 내려간다', async () => {
    await drawnSame(drawing, setupOf([inquiry(1, { line_ref: { day: '2026-11-30' } })], { state: { askId: 1 } }), async () => {
      await settled();
      await wait();
    });
    expect(scrolled).toEqual(['1 {"block":"center"}', '1 {"block":"center"}']);
  });
  it('그사이 누가 답했으면 이미 답한 문의라고 알린다', async () => {
    const seen = await seenSame(drawing, setupOf([inquiry(1, { status: 'DONE' })], { state: { askId: 1 } }));
    expect(textOfScreen(seen)).toContain('이미 답한 문의입니다.');
    expect(scrolled).toEqual([]);
  });
});
