import { describe, expect, it } from 'vitest';

import { board, row, table } from './pieces';
import { cell, chart, html, submit, timeline } from './records';
import { cut, expectSame, json, page, type Stage } from './support';

const SAVE = 'POST /api/orders/7/as/billing';
const CHART = 'GET /erp/as/timeline/7';
const BADGE = '<span class="erp-as-billing-badge" role="button" tabindex="0" data-billing-filter="paid">유상</span>';
const NEW = '<div class="as-tl-item" data-log-id="L9"><span class="as-tl-chip">비용</span><div class="as-tl-item__body"><div>유상</div><div>5만원</div></div></div>';
const saved = json({ success: true, state_text: '유상 50,000원', badge_html: BADGE, html: NEW });
const screen = (records = timeline()) => board(table(row({ timeline: cell(), billing: BADGE })) + records);

const decide = (type: string, amount: string, reason: string) => async ({ press, put, keep, send }: Stage) => {
  await press('.as-billing-edit');
  await put('.as-billing-type', type, 'change');
  await put('.as-billing-amount', amount);
  await put('.as-billing-reason', reason);
  keep();
  await send('.as-billing-form', submit());
};

describe('비용 배지', () => {
  it.each([['?tab=complete', 'billing=paid'], ['?billing=paid', '"/erp/as'], ['?billing=free', 'billing=paid']])('%s 에서 누르면 거르기를 바꾼다', async (query, expected) => {
    const { log } = await expectSame({ html: screen(), query }, ({ press }) => press('.erp-as-billing-badge'));
    expect(JSON.stringify(log.slice(-1))).toContain(expected);
  });

  it('Enter 와 빈칸으로도 눌린다', async () => {
    const { log } = await expectSame({ html: screen() }, async ({ key }) => {
      for (const name of ['Enter', ' ', 'a']) await key('.erp-as-billing-badge', name);
    });
    expect(log).toHaveLength(3);
  });
});

describe('비용 정하기', () => {
  it.each([['paid', '50000', ' 소비자 잘못 '], ['paid', '', ''], ['free', '50000', '보증 기간'], ['undecided', '', '']])('%s · 금액 "%s" 로 저장한다', async (type, amount, reason) => {
    const { log, screens } = await expectSame({ html: screen(), answers: { [SAVE]: saved } }, decide(type, amount, reason));
    expect(JSON.stringify(log[1])).toContain(type);
    expect(screens[1]).toContain('비용 유상 50,000원');
    expect(screens[1]).toContain('타임라인 3');
  });

  it('같은 값이면 기록이 늘지 않고 배지는 지워질 수 있다', async () => {
    const answers = { [SAVE]: json({ success: true, state_text: '무상', badge_html: '' }) };
    const { screens } = await expectSame({ html: screen(), answers }, decide('free', '', ''));
    expect(screens[1]).not.toContain('erp-as-billing-badge');
  });

  it('첫 기록이면 "기록 없음"을 지운다', async () => {
    const records = timeline({ first: '', stream: '', more: false });
    const { screens } = await expectSame({ html: screen(records), answers: { [SAVE]: saved } }, decide('paid', '1000', ''));
    expect(screens[1]).not.toContain('as-timeline__empty');
  });

  it('회차 차트에서는 차트를 다시 받는다', async () => {
    const { log } = await expectSame({ html: screen(chart()), answers: { [SAVE]: saved, [CHART]: html(chart('<p>새 차트</p>')) } }, decide('paid', '1000', ''));
    expect(log).toHaveLength(3);
  });

  it.each([
    ['까닭 있는 거절', json({ success: false, message: '사유를 적어 주세요.' }, 400)], ['까닭 없는 거절', json({ success: false }, 400)],
    ['로그인 화면', page(200)], ['권한 없음', page(403)], ['끊김', cut],
  ])('%s이면 알리고 칸을 열어 둔다', async (_name, answer) => {
    const { log, screens } = await expectSame({ html: screen(), answers: { [SAVE]: answer } }, decide('paid', '1000', '까닭'));
    expect(JSON.stringify(log.slice(-1))).toContain('경고');
    expect(screens[1]).toContain('as-billing-form');
  });

  it('두 번 열지 않고 취소하면 닫는다', async () => {
    const { screens } = await expectSame({ html: screen() }, async ({ press, keep }) => {
      await press('.as-billing-edit');
      await press('.as-billing-edit');
      keep();
      await press('.as-billing-cancel');
    });
    expect(screens[0]?.match(/as-billing-form/g)).toHaveLength(1);
    expect(screens[1]).not.toContain('as-billing-form');
  });

  it('저장하는 동안 또 눌러도 한 번만 보낸다', async () => {
    const { log } = await expectSame({ html: screen(), answers: { [SAVE]: saved } }, async ({ press, settle }) => {
      await press('.as-billing-edit');
      document.querySelector('.as-billing-form')?.dispatchEvent(submit());
      document.querySelector('.as-billing-form')?.dispatchEvent(submit());
      await settle();
    });
    expect(log).toHaveLength(2);
  });
});
