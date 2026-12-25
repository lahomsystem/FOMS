/** 직접 넣는 줄을 저장하고 주문을 찾는다: 옛 조각과 새 조각에 같은 값을 적어 견준다. */

import { describe, expect, it } from 'vitest';
import { settled } from '../support/screen';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { FULL, LINES, SAVE_NEW, box, drawing, fill, setupOf, withoutLines } from './manual-support';
import type { Values } from './manual-support';
import { drawnSame, monthOf, postsOf, seenSame, textOfScreen } from './panel-support';
import type { Screen } from './panel-support';
import { bad, fixToday, good } from './support';
import { person } from './table-support';

fixToday();

const ORDER = `GET ${LINES}/order/1201`;
const SAVE = `POST ${LINES}`;
const save = async (screen: Screen, values: Values): Promise<void> => {
  fill(screen, values);
  await screen.press(SAVE_NEW);
};
const waitLookup = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 400); });

describe('보내는 값', () => {
  const cases: [string, Values, object | null][] = [
    ['모두 적음', {}, { units: 2.5, work_amount: 150000, freight_amount: 10000 }],
    ['빈 자수와 빈 운임은 0', { units: '', freight: '' }, { units: 0, freight_amount: 0 }],
    ['시공비 0', { work: '0' }, { work_amount: 0 }],
    ['시공비에 적은 빼기는 칸에서 지워진다', { work: '-30,000' }, { work_amount: 30000 }],
    ['자수와 운임에 적은 빼기도 지워진다', { units: '-1.5', freight: '-1' }, { units: 1.5, freight_amount: 1 }],
    ['빈 시공비', { work: '' }, null],
    ['빈칸만 적은 시공비', { work: '  ' }, null],
    ['글로 적은 시공비', { work: '십만' }, null],
    ['소수 시공비', { work: '10.5' }, null],
    ['글로 적은 자수는 칸에서 지워져 0', { units: '두 자' }, { units: 0 }],
    ['점이 둘이면 앞의 점만 남는다', { units: '1.2.3' }, { units: 1.23 }],
    ['글로 적은 운임은 칸에서 지워져 0', { freight: '무료' }, { freight_amount: 0 }],
    ['날짜 없음', { date: '' }, null],
    ['주문 없음', { order: ' ' }, null],
    ['주문에 글', { order: '12a' }, null],
    ['우물 정과 앞의 0', { order: ' # 01201 ' }, { order_id: 1201 }],
    ['제품이 빈칸', { item: '  ' }, null],
    ['여럿이 틀림', { date: '', order: 'x', item: '', work: '' }, null],
  ];
  it.each(cases)('%s', async (_name, values, body) => {
    const seen = await seenSame(drawing, setupOf(withoutLines), async (screen) => {
      await save(screen, { ...FULL, ...values });
      screen.look('누른 뒤');
      await settled();
    });
    const sent = postsOf(seen).map((post) => post.body);
    if (body) expect(sent).toEqual([expect.objectContaining(body)]);
    else expect(sent).toEqual([]);
  });

  it('원과 쉼표를 붙인 값', () => drawnSame(drawing, setupOf(withoutLines), (screen) => save(screen, { ...FULL, work: '1,500,000원', units: '2.5자', freight: '+3' })));
  it('화면에 적어 둔 주소로 보낸다', () => drawnSame(drawing, setupOf(withoutLines, {
    manualApi: '/other', replies: { 'GET /other/order/1201': () => good({}), 'POST /other': () => good({}) },
  }), (screen) => save(screen, FULL)));

  it('저장하면 날짜만 남기고 비운 뒤 주문 번호 칸으로 간다', async () => {
    const seen = await seenSame(drawing, setupOf(withoutLines), (screen) => save(screen, FULL));
    expect(textOfScreen(seen)).toContain('11/07(토) 줄을 넣었습니다.');
    expect(seen.screens.끝?.[0]).toContain('order');
  });
});

describe('저장이 안 될 때', () => {
  const refusals: [string, Reply][] = [
    ['400', () => bad(400, '날짜가 틀렸습니다.')], ['403', () => bad(403, '권한이 없습니다.')], ['409', () => bad(409, '마감한 달입니다.')],
    ['까닭 없음', () => bad(500, null)], ['화면 답', () => page(502)], ['끊김', () => cut],
  ];
  it.each(refusals)('거절: %s', (_name, reply) => drawnSame(drawing, setupOf(withoutLines, { replies: { [SAVE]: reply } }), async (screen) => {
    await save(screen, FULL);
    screen.look('거절');
    screen.answer(SAVE, () => good({}));
    await screen.press(SAVE_NEW);
  }));
  it.each(refusals.slice(2))('주문을 못 찾음: %s', (_name, reply) => drawnSame(drawing, setupOf(withoutLines, { replies: { [ORDER]: reply } }), async (screen) => {
    await save(screen, FULL);
    screen.look('못 찾음');
    screen.answer(ORDER, () => good({ customer_name: '손님한' }));
    await screen.press(SAVE_NEW);
  }));
  it('없는 주문이면 저장하지 않고, 다시 눌러도 다시 묻지 않는다', async () => {
    const seen = await seenSame(drawing, setupOf(withoutLines, { replies: { [ORDER]: () => bad(404, '없는 주문 번호입니다.') } }), async (screen) => {
      await save(screen, FULL);
      await screen.press(SAVE_NEW);
    });
    expect(seen.requests).toHaveLength(1);
    expect(textOfScreen(seen)).toContain('없는 주문 번호입니다.');
  });
});

describe('누르는 법', () => {
  it('겹쳐 눌러도 한 번만 보낸다', async () => {
    const seen = await seenSame(drawing, setupOf(withoutLines), async (screen) => {
      fill(screen, FULL);
      screen.panel.querySelector<HTMLElement>(SAVE_NEW)?.click();
      screen.look('보내는 중');
      screen.key(box('work'), { key: 'Enter' });
      await screen.press(SAVE_NEW);
    });
    expect(postsOf(seen)).toHaveLength(1);
  });
  it('Enter 로 저장한다. 한글을 짜맞추는 중이거나 날짜 칸이면 아니다', async () => {
    const seen = await seenSame(drawing, setupOf(withoutLines), async (screen) => {
      fill(screen, { ...FULL, work: '' });
      const passed = [
        screen.key(box('item'), { key: 'Enter', isComposing: true }), screen.key(box('item'), { key: 'Enter', keyCode: 229 }),
        screen.key(box('date'), { key: 'Enter' }), screen.key(box('item'), { key: 'a' }),
      ];
      await settled();
      screen.look(`지나감 ${passed.join()}`);
      const stopped = screen.key(box('item'), { key: 'Enter' });
      await settled();
      screen.look(`막음 ${String(stopped)}`);
    });
    expect(Object.keys(seen.screens)).toEqual(['지나감 true,true,true,true', '막음 false', '끝']);
    expect(textOfScreen(seen)).toContain('시공비를 적어 주세요. 드릴 돈이 없으면 0을 적어 주세요.');
  });
  it('저장하는 사이 다른 기사님이나 다른 달을 열어도 처음 자리만 비운다', () => {
    const people = () => ({ ...monthOf(person('가람')), people: [person('가람'), person('나루')] });
    return drawnSame(drawing, setupOf(people), async (screen) => {
      const late = delayed();
      screen.answer(SAVE, () => late.reply);
      await save(screen, FULL);
      screen.look('기다림');
      screen.state.panelKey = 'key-나루';
      screen.draw();
      screen.type(box('item'), '나루 것');
      late.send(good({}));
      await settled();
      screen.look('다른 분');
      screen.state.panelKey = 'key-가람';
      screen.draw();
      screen.look('돌아옴');
      screen.state.month = '2026-10';
      screen.draw();
    });
  });
});

describe('주문 찾기', () => {
  it('치다가 멈추면 찾고, 그사이 바꾼 번호의 늦은 답은 버린다', () => drawnSame(drawing, setupOf(withoutLines), async (screen) => {
    const late = delayed();
    screen.answer(ORDER, () => late.reply);
    screen.type(box('order'), '12');
    screen.type(box('order'), '1201');
    screen.look('치는 중');
    await waitLookup();
    screen.look('찾는 중');
    screen.type(box('order'), '1300');
    screen.look('바꿈');
    late.send(good({ customer_name: '늦은 손님' }));
    await settled();
    screen.look('늦은 답');
    await waitLookup();
    screen.look('새 답');
    screen.type(box('order'), 'x');
    await waitLookup();
  }));
  it('빈 답이면 고객과 주소가 없다고 보인다', () => drawnSame(drawing, setupOf(withoutLines), async (screen) => {
    screen.type(box('order'), '1400');
    await waitLookup();
  }));
  it('치자마자 창을 다시 그리면 바로 찾는다', () => drawnSame(drawing, setupOf(withoutLines), async (screen) => {
    screen.type(box('order'), '1201');
    screen.draw();
    await settled();
    screen.look('다시 그림');
    await waitLookup();
  }));
  it('끊겼던 번호는 저장할 때 다시 묻는다', async () => {
    const seen = await seenSame(drawing, setupOf(withoutLines, { replies: { [ORDER]: () => cut } }), async (screen) => {
      fill(screen, FULL);
      await waitLookup();
      screen.look('끊김');
      screen.answer(ORDER, () => good({}));
      await screen.press(SAVE_NEW);
    });
    expect(seen.requests.filter(({ path }) => path.endsWith('/1201'))).toHaveLength(2);
  });
});
