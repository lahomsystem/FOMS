import { describe, expect, it } from 'vitest';

import { board, card, chip, row, table } from './pieces';
import { cut, expectSame, json, page } from './support';

const SAVE = 'POST /api/update_order_field';
const CHIP = '.erp-as-avail-chip';
const both = board(table(row()) + card());

describe('방문 가능시간', () => {
  it('요일과 시간을 고르고 적어 저장하면 표와 카드가 함께 바뀐다', async () => {
    const answer = json({ success: true, normalized_value: { days: 'weekday', time: 'pm', note: '전화 먼저' } });
    const { screens } = await expectSame({ html: both, answers: { [SAVE]: answer } }, async ({ keep, press, put }) => {
      await press(CHIP);
      keep();
      await press('.erp-as-avail-pop [data-seg="days"]:nth-child(2)');
      await press('.erp-as-avail-pop [data-seg="time"]:nth-child(3)');
      await put('.erp-as-avail-pop__note', ' 전화 먼저 ', 'input');
      keep();
      await press('.erp-as-avail-pop [data-act="save"]');
    });
    expect(screens[2]).not.toBe(screens[1]);
  });

  it('초기화하면 비운다', async () => {
    const set = `<div data-order-id="7">${chip({ days: 'weekend', time: 'am', note: '벨 누르지 않기', label: '주말·오전' })}</div>`;
    const { log } = await expectSame({ html: board(set), answers: { [SAVE]: json({ success: true, normalized_value: null }) } }, async ({ keep, press }) => {
      await press(CHIP);
      keep();
      await press('.erp-as-avail-pop [data-act="clear"]');
    });
    expect(JSON.stringify(log)).toContain('초기화했습니다');
  });

  it.each([
    ['정리한 값이 없는 답', json({ success: true })],
    ['거절', json({ success: false, message: '권한이 없습니다.' }, 403)],
    ['까닭 없는 거절', json({ success: false })],
    ['로그인 화면', page(200)],
    ['끊김', cut],
  ])('저장 답이 %s일 때', async (_name, answer) => {
    await expectSame({ html: both, answers: { [SAVE]: answer } }, async ({ press }) => {
      await press(CHIP);
      await press('.erp-as-avail-pop [data-seg="days"]:last-child');
      await press('.erp-as-avail-pop [data-act="save"]');
    });
  });

  it('다시 누르거나 바깥을 누르거나 Esc 를 누르면 닫는다', async () => {
    const { screens } = await expectSame({ html: both }, async ({ keep, press, key }) => {
      await press(CHIP);
      await press(CHIP);
      keep();
      await press(CHIP);
      await press('.erp-as-avail-pop__label');
      keep();
      await press('.erp-as-status-cell');
      keep();
      await press(CHIP);
      await key('body', 'Escape');
      keep();
      await press(CHIP);
      await press(`.erp-as-mobile-card ${CHIP}`);
    });
    expect(screens[1]).toContain('erp-as-avail-pop__label');
    expect(screens[3]).toBe(screens[0]);
  });
});
