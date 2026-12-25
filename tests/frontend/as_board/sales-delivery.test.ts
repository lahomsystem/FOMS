import { describe, expect, it } from 'vitest';

import { board, row, table } from './pieces';
import { cut, expectSame, json, late, page, type Options } from './support';
import { actionButton, DELIVERY, deliveryCell, openButton } from './windows';

const NEARBY = 'GET /api/orders/nearby';
const SAVE = 'POST /api/orders/7/sales-delivery';
const FIELD = 'POST /api/update_order_field';
const first = {
  id: 21, type: '실측', date: '2026-12-17T09:00', time: '10:00', manager: '이영희', customer_name: '김철수 <2>', address: '서울시 중구 2',
  distance_km: 1.4, dist_km: 1.2, duration_min: 6, score_text: '차량 5분',
};
const second = { id: 22, date: '미정', customer_name: '홍길동', address: '', dist_km: 3, score_text: '가까움' };
const third = { id: 23, date: '2026-12-20', customer_name: '', address: '서울' };
const found = { success: true, by_distance: [first, second, third], by_date: [third, first], by_combined: [], search_radius_km: 30 };
const screen = (...cells: string[]): string => board(table(row({ timeline: deliveryCell(...cells) })) + DELIVERY);
const refusals = [
  ['까닭 있는 거절', json({ success: false, message: '권한이 없습니다.' }, 403)], ['까닭 없는 거절', json({ success: false })],
  ['로그인 화면', page(200)], ['끊김', cut],
] as const;
const with_ = (answers: Options['answers'], button = openButton()): Options => ({ html: screen(button), looseGaps: true, answers: { [NEARBY]: json(found), ...answers } });
const OPEN = '.js-as-sd-open';

describe('태울 실측 일정 찾기', () => {
  it('가까운 차례로 보여 주고 갈래를 바꾼다', async () => {
    const { log, screens } = await expectSame(with_({}), async ({ press, keep }) => {
      await press(OPEN);
      keep();
      await press('[data-sd-sort="date"]');
      keep();
      await press('[data-sd-sort="combined"] i');
    });
    expect(log[2]).toContain('?kind=measurement&address=%EC%84%9C%EC%9A%B8%EC%8B%9C+%EC%A4%91%EA%B5%AC+1&exclude_id=7&lat=37.5&lng=127.1');
    expect(screens[0]).toContain('1.4km');
    expect(screens[0]).toContain('약 3km');
    expect(screens[2]).toContain('이 정렬에는 후보가 없습니다.');
  });

  it.each([
    ['자리와 이름을 모름', openButton({ lat: '', lng: '', customer: '' }), found], ['주소가 없음', openButton({ address: '' }), found],
    ['반경이 없음', openButton(), { ...found, search_radius_km: null }], ['찾은 일정이 없음', openButton(), { success: true, by_distance: [] }],
  ])('%s', async (_name, button, answer) => {
    await expectSame({ html: screen(button), looseGaps: true, answers: { [NEARBY]: json(answer) } }, ({ press }) => press(OPEN));
  });

  it.each(refusals)('%s이면 창 안에 까닭을 적는다', async (_name, answer) => {
    const { screens } = await expectSame({ html: screen(openButton()), answers: { [NEARBY]: answer } }, ({ press }) => press(OPEN));
    expect(screens[0]).toContain('erp-as-sd-modal__hint--error');
  });

  it('찾지 못한 뒤 다시 열면 앞의 안내를 치운다', async () => {
    await expectSame(with_({ [NEARBY]: [json({ success: true }), late(500, json(found))] }), async ({ press, keep, pass }) => {
      await press(OPEN);
      await press(OPEN);
      keep();
      await pass(500);
    });
  });

  it('창이 없는 화면이면 새로고침하라고 알린다', async () => {
    const { log } = await expectSame({ html: board(table(row({ timeline: deliveryCell(openButton()) }))) }, ({ press }) => press(OPEN));
    expect(log[1]).toContain('알림');
  });
});

describe('실측 일정에 태우기', () => {
  it.each([[false, 'assign'], [true, 'reassign']])('이미 태웠는지(%s)에 맞게 보낸다', async (reassign, action) => {
    const { log } = await expectSame(with_({ [SAVE]: json({ success: true }) }, openButton({ reassign })), async ({ press }) => {
      await press(OPEN);
      await press('.js-as-sd-pick[data-ref-order-id="21"]');
    });
    expect(log[3]).toContainEqual({ action, ref_order_id: 21 });
    expect(log.slice(-1)[0]).toContain('주소 옮김');
  });

  it.each(refusals)('%s이면 까닭을 적고 다시 누를 수 있다', async (_name, answer) => {
    const { log } = await expectSame(with_({ [SAVE]: [answer, json({ success: true })] }), async ({ press, keep }) => {
      await press(OPEN);
      await press('.js-as-sd-pick');
      keep();
      await press('.js-as-sd-pick');
    });
    expect(log.slice(-1)[0]).toContain('주소 옮김');
  });

  it('저장이 끝나기 전에 화면을 갈아 끼워도 똑같이 끝난다', async () => {
    await expectSame(with_({ [SAVE]: late(500, json({ success: true })) }), async ({ press, swap, pass }) => {
      await press(OPEN);
      await press('.js-as-sd-pick');
      await swap(screen(openButton({ reassign: true })));
      await pass(500);
      await press(OPEN);
      await press('.js-as-sd-pick');
      await pass(500);
    });
  });
});

describe('택배로 보내기', () => {
  it.each(['.in-empty', '.in-footer'])('적은 택배사와 송장 번호를 보낸다(%s)', async (selector) => {
    const { log } = await expectSame(with_({ [NEARBY]: json({ success: true }), [SAVE]: json({ success: true }) }), async ({ press, put }) => {
      await press(OPEN);
      await put('#salesDeliveryCarrier', ' 가나택배 ');
      await put('#salesDeliveryTracking', ' 123 ');
      await press(selector);
    });
    expect(log[3]).toContainEqual({ action: 'parcel', carrier: '가나택배', tracking_no: '123' });
  });

  it.each(refusals)('%s이면 창 안에 까닭을 적는다', async (_name, answer) => {
    await expectSame(with_({ [SAVE]: answer }), async ({ press }) => {
      await press(OPEN);
      await press('.in-footer');
    });
  });
});

describe('줄 안의 단추', () => {
  const HOOKS = [['unassign', 'unassign'], ['deliver', 'deliver'], ['undeliver', 'undeliver'], ['parcel-cancel', 'parcel_cancel'], ['ack', 'ack']] as const;

  it.each(HOOKS)('%s', async (hook, action) => {
    const { log } = await expectSame({ html: screen(actionButton(`js-as-sd-${hook}`)), answers: { [SAVE]: late(300, json({ success: true })) } }, async ({ press, keep, pass }) => {
      await press(`.js-as-sd-${hook} i`);
      keep();
      await pass(300);
    });
    expect(log[1]).toContainEqual({ action });
    expect(log).toHaveLength(4);
  });

  it.each(refusals)('%s이면 줄과 알림에 까닭을 적는다', async (_name, answer) => {
    const { log } = await expectSame({ html: screen(actionButton('js-as-sd-deliver')), answers: { [SAVE]: answer } }, ({ press }) => press('.js-as-sd-deliver'));
    expect(log).toHaveLength(3);
  });

  it('주문을 모르면 보내지 않는다', async () => {
    const { log } = await expectSame({ html: board(deliveryCell(actionButton('js-as-sd-ack'))) }, ({ press }) => press('.js-as-sd-ack'));
    expect(log).toHaveLength(1);
  });
});

describe('영업/택배로 나누기', () => {
  const button = (active: number): string => `<button type="button" class="as-sales-delivery-btn" data-sales-delivery-active="${active}"><i></i></button>`;
  const CLICK = '.as-sales-delivery-btn';

  it.each([[0, ''], [1, ''], [0, '2026-12-14'], [1, '2026-12-14']])('지금 %s, 완료일 "%s"', async (active, done) => {
    const { log } = await expectSame({ html: board(table(row({ done, timeline: button(active) }))), answers: { [FIELD]: json({ success: true, data: {} }) } },
      ({ press }) => press(CLICK));
    expect(log.slice(-1)[0]).toContain('주소 옮김');
  });

  it('고치던 완료일을 먼저 저장한다', async () => {
    await expectSame({ html: board(table(row({ timeline: button(0) }))), answers: { [FIELD]: json({ success: true }) } }, async ({ press, put }) => {
      await put('[data-field="as_completed_date"]', '2026-12-15', 'input');
      await press(CLICK);
    });
  });

  it.each(refusals)('%s이면 알리고 다시 누를 수 있다', async (_name, answer) => {
    await expectSame({ html: board(table(row({ timeline: button(0) }))), answers: { [FIELD]: answer } }, ({ press }) => press(CLICK));
  });

  it('주문을 모르면 알린다', async () => {
    const { log } = await expectSame({ html: board(button(0)) }, ({ press }) => press(CLICK));
    expect(log[1]).toContain('알림');
  });
});
