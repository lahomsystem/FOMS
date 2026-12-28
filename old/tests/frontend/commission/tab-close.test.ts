/** 영업 수수료 탭의 마감: 확인 창 · 마감 · 마감 기록 · 지급 완료 · 마감 취소 · 세부를 옛 스크립트와 견준다. */

import { expect, it } from 'vitest';
import { need, settled } from '../support/screen';
import { cut, delayed, json, page, type Server } from '../support/server';
import { answer, bad, basis, change, CLOSINGS, expectSame, good, keep, ROWS } from './support';

const PREVIEW = 'GET /api/sales-commission/closings/preview';
const CLOSE = 'POST /api/sales-commission/closings';
const PAID = 'POST /api/sales-commission/closings/31/paid';
const CANCEL = 'DELETE /api/sales-commission/closings/31';
const TOTALS = { gross: 100000, tax_income: 3000, tax_local: 300, vat: 10000, net: 96700 };
const PREVIEW_DATA = {
  lines: [{}, {}], totals: TOTALS, tax_type: 'WITHHOLD_3_3', can_close: true, adjust_count: 1, adjust_total: -6000,
  waiting_counts: { WAIT_COST: 2, WAIT_RATE: 1 },
  adjust_skipped: [{ reason_text: '지운 주문' }, {}, { reason_text: '지운 주문' }],
};
const LINE = {
  completion_month: '2026-10', order_id: 101, label: '시험고객 · <장>', deal_type: 'LAHOM', shipping_price: 1000,
  install_cost: 200, deduction_total: -30, rate_bp: 350, commission: 28,
};
const ITEMS = [
  { id: 31, user_id: 9, month: '2026-10', line_count: 2, status: 'CLOSED', tax_type: 'WITHHOLD_3_3', ...TOTALS,
    closed_at: '2026-11-01T09:00:00', lines: [LINE, { kind: 'ADJUST', label: '', rate_bp: null, deal_type: 'ODD' }, null] },
  { id: 30, user_id: 9, month: '2026-09', status: 'PAID', paid_at: '2026-10-05T10:00:00', tax_type: 'VAT_10', ...TOTALS, lines: [] },
  { id: 29, user_id: 9, month: '2026-08', status: 'ODD' },
];
const setup = (server: Server): void => { server.on(CLOSINGS, () => good({ closings: ITEMS })); };

async function click(root: HTMLElement, selector: string): Promise<void> {
  need(root, selector).click();
  await settled();
  keep(root);
}
const openClose = (root: HTMLElement): Promise<void> => click(root, '[data-settlement-cm-close-open]');
const confirmClose = (root: HTMLElement): Promise<void> => click(root, '[data-settlement-cm-close-confirm]');
const cancelDialog = (root: HTMLElement): Promise<void> => click(root, '[data-settlement-cm-close-cancel]');
const paid = (root: HTMLElement): Promise<void> => click(root, '[data-settlement-cm-closing-paid="31"]');
const cancel = (root: HTMLElement): Promise<void> => click(root, '[data-settlement-cm-closing-cancel="31"]');
const detail = (root: HTMLElement, id: number): Promise<void> => click(root, `[data-settlement-cm-closing-detail="${id}"]`);

it('확인 창의 미리 보기. 세금 방식과 막는 까닭마다', async () => {
  for (const data of [
    PREVIEW_DATA,
    { ...PREVIEW_DATA, tax_type: 'VAT_10', adjust_count: 2, adjust_total: 500, waiting_counts: {}, adjust_skipped: [] },
    { ...PREVIEW_DATA, tax_type: 'NONE', adjust_total: 0, can_close: false, block_reason: '이미 마감했어요.' },
    { can_close: false },
  ]) {
    await expectSame(async (root, server) => {
      server.on(PREVIEW, () => good(data));
      await openClose(root);
      server.on(CLOSE, () => good({}));
      await confirmClose(root);
    });
  }
});

it('미리 보기를 못 받았을 때와 닫기', async () => {
  for (const reply of [bad(400, '아직 달이 안 끝났어요.'), bad(403, null), page(500), cut]) {
    await expectSame(async (root, server) => {
      server.on(PREVIEW, () => reply);
      await openClose(root);
      await confirmClose(root);
      await cancelDialog(root);
      server.on(PREVIEW, () => good(PREVIEW_DATA));
      await openClose(root);
    });
  }
});

it('그만두면 보내지 않고, 마감하면 표와 기록을 다시 받는다', async () => {
  const sent = await expectSame(async (root, server) => {
    server.on(PREVIEW, () => good(PREVIEW_DATA));
    server.on(CLOSE, () => good({}));
    await openClose(root);
    await cancelDialog(root);
    await openClose(root);
    server.on(CLOSINGS, () => good({ closings: ITEMS }));
    await confirmClose(root);
  });
  expect(sent.filter((each) => each.method === 'POST').map((each) => each.body)).toEqual([{ user_id: 9, month: '2026-11' }]);
});

it('마감이 거절되거나 겹치거나 끊기면 창에 까닭을 적고 단추를 다시 연다', async () => {
  for (const reply of [bad(400, '막혔어요.'), bad(403, null), bad(409, '이미 마감했어요.'), page(500), cut, json({ success: false })]) {
    await expectSame(async (root, server) => {
      server.on(PREVIEW, () => good(PREVIEW_DATA));
      server.on(CLOSE, () => reply);
      await openClose(root);
      await confirmClose(root);
      server.on(CLOSE, () => good({}));
      await confirmClose(root);
    });
  }
});

it('마감하기를 거듭 눌러도 한 번만 보낸다', async () => {
  const sent = await expectSame(async (root, server) => {
    const slow = delayed();
    server.on(PREVIEW, () => good(PREVIEW_DATA));
    server.on(CLOSE, () => slow.reply);
    await openClose(root);
    await confirmClose(root);
    await confirmClose(root);
    slow.send(good({}));
    await settled();
  });
  expect(sent.filter((each) => each.method === 'POST')).toHaveLength(1);
});

it('실측일 기준에서는 마감 단추를 감춘다', () => expectSame(async (root) => {
  await basis(root, 'measurement');
  await basis(root, 'completion');
}));

it('마감 기록을 그리고 세부를 펼치고 접는다', () => expectSame(async (root) => {
  await detail(root, 31);
  await detail(root, 30);
  await detail(root, 29);
  await detail(root, 31);
  await detail(root, 31);
}, { setup }));

it('마감 기록이 없거나 못 받았을 때, 늦게 온 옛 기록', async () => {
  for (const reply of [good({ closings: [] }), good({}), bad(403, null), bad(500, '바빠요.'), page(502), cut]) {
    await expectSame(async () => undefined, { setup: (server) => server.on(CLOSINGS, () => reply) });
  }
  for (const late of [good({ closings: ITEMS }), cut]) {
    await expectSame(async (root, server) => {
      const slow = delayed();
      server.on(CLOSINGS, () => slow.reply);
      await change(root, need<HTMLSelectElement>(root, '[data-settlement-cm-user]'), '13');
      server.on(CLOSINGS, () => good({ closings: [] }));
      await change(root, need<HTMLSelectElement>(root, '[data-settlement-cm-user]'), '9');
      slow.send(late);
    });
  }
});

it('지급 완료: 묻고 그만두면 보내지 않는다. 성공 · 거절 · 겹침 · 끊김', async () => {
  for (const reply of [good({}), bad(400, '안 돼요.'), bad(409, null), page(500), cut]) {
    const sent = await expectSame(async (root, server) => {
      server.on(PAID, () => reply);
      answer(false);
      await paid(root);
      answer(true);
      await paid(root);
    }, { setup });
    expect(sent.filter((each) => each.method === 'POST')).toHaveLength(1);
  }
});

it('마감 취소: 사유 창에서 그만두거나 비우면 보내지 않는다. 성공 · 거절 · 겹침 · 끊김', async () => {
  for (const reply of [good({}), bad(403, null), bad(409, '지급한 달이에요.'), page(500), cut]) {
    const sent = await expectSame(async (root, server) => {
      server.on(CANCEL, () => reply);
      server.on(ROWS, () => good({ rows: [] }));
      for (const reason of [null, '', '  ', ' 다시 셀게요 ']) {
        answer(reason);
        await cancel(root);
      }
    }, { setup });
    expect(sent.filter((each) => each.method === 'DELETE').map((each) => each.body)).toEqual([{ reason: '다시 셀게요' }]);
  }
});

it('내려받기 주소는 그 사람과 그 달이다', () => expectSame(async (root) => {
  expect(need<HTMLAnchorElement>(root, 'a[download]').getAttribute('href'))
    .toBe('/api/sales-commission/export.csv?user_id=9&month=2026-10');
}, { setup }));
