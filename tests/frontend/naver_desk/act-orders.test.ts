/** 옛 주문 정리 · 붙일 주문 찾기 · 남은 주문. 관계를 잘못 보내면 손님에게 받을 돈이 틀어진다. */

import { expect, it } from 'vitest';
import { DONE, HOME, PAGE, QUEUED, REFUSALS, STATE, desk, modal, ok, page, posts, pressEach } from './parts';
import { same, type Reply, type Side } from './twin';

const REASONS = '<option value=""></option><option value="INTENT_CHANGED">마음이 바뀜</option>';

function strip(values = ''): string {
  return desk(`<button class="wb-origin-open" data-link-id="21" data-pane-url="/admin/naver-ingest/triage?link_id=21">옛 주문</button>
    <button class="wb-origin-act" data-link-id="21" data-order-no="2026000000000001" data-count="3" data-amount="120,000" ${values}>정리</button>`,
  `<div class="modal" id="wb-modal-origin-cancel"><p id="wb-origin-cancel-who"></p><select id="wb-origin-cancel-reason">${REASONS}</select>
    <input id="wb-origin-cancel-detail" value="앞 줄에서 적은 말"><button id="wb-origin-cancel-confirm" disabled>취소</button></div>
    <div class="modal" id="wb-modal-origin-return"><p id="wb-origin-return-who"></p><p id="wb-origin-return-scope"></p>
    <select id="wb-origin-return-reason">${REASONS}</select><input id="wb-origin-return-detail" value="앞 줄에서 적은 말">
    <input type="checkbox" id="wb-origin-return-approve" checked><p id="wb-origin-return-approve-warn"></p><button id="wb-origin-return-confirm" disabled>반품</button></div>`);
}

it('옛 주문은 다시 읽지 못해도 열고, 못 읽었다고 알린다', async () => {
  const seen = await pressEach(strip(), `POST ${HOME}21/refresh`, (side) => side.click('.wb-origin-open'));
  expect(Object.values(seen).every((lines) => lines.some((line) => line.startsWith('이동 href')))).toBe(true);
  expect((seen['끊김'] ?? []).some((line) => line.startsWith('알림 다시 읽기를'))).toBe(true);
});

it('다시 읽지 않은 옛 주문이면 창을 열지 않고 다시 읽기만 한다', async () => {
  const seen = await pressEach(strip('data-stale="1"'), `POST ${HOME}21/refresh`, (side) => side.click('.wb-origin-act'));
  expect((seen['잘됨'] ?? []).some((line) => line.startsWith('창 열기'))).toBe(false);
});

it('띠에서 옛 주문을 취소한다', async () => {
  const seen = await pressEach(strip('data-kind="cancel" data-customer="홍길동"'), `POST ${HOME}21/cancel`, async (side) => {
    await side.click('.wb-origin-act');
    await side.click('#wb-origin-cancel-confirm');
    await side.fill('#wb-origin-cancel-reason', 'INTENT_CHANGED', 'change');
    await side.click('#wb-origin-cancel-confirm');
  });
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}21/cancel {"detail":"","reason":"INTENT_CHANGED"}`]);
});

it.each([['3', true], ['2', false], ['', false]])('띠에서 옛 주문을 반품한다. 나간 것 "%s"', async (sent, approve) => {
  const seen = await pressEach(strip(`data-kind="return" data-return-count="${sent}"`), `POST ${HOME}21/return`, async (side) => {
    await side.click('.wb-origin-act');
    await side.click('#wb-origin-return-confirm');
    await side.fill('#wb-origin-return-reason', 'INTENT_CHANGED', 'change');
    await side.check('#wb-origin-return-approve', approve);
    await side.click('#wb-origin-return-confirm');
  });
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}21/return {"approve":${String(approve)},"detail":"","reason":"INTENT_CHANGED"}`]);
});

it.each<[string, Reply[]]>([
  ['이번에 실패했다', [ok({ rev: 'b', last_error: '재고 없음', last_error_at: '9' })]],
  ['옛 실패만 남아 있다', [ok({ rev: 'b', last_error: '옛 실패', last_error_at: 'old' })]],
  ['끝내 안 온다', [ok({ rev: 'a' })]],
  ['자꾸 끊긴다', ['cut']],
])('띠에서 보낸 뒤 %s', async (_name, states) => {
  const html = strip('data-kind="cancel"');
  await same({ html, answers: { [`POST ${HOME}21/cancel`]: ok({ rev: 'a', err_at: 'old' }), [STATE]: states, [PAGE]: page(html) } }, async (side) => {
    await side.click('.wb-origin-act');
    await side.fill('#wb-origin-cancel-reason', 'INTENT_CHANGED', 'change');
    await side.click('#wb-origin-cancel-confirm');
    await side.wait(3000);
    await side.wait(30000);
  });
});

function plan(id: string, reason = ''): string {
  return `<button class="wb-attach" data-order-id="${id}" data-relation="REPAY">재결제</button><button class="wb-attach addon" data-order-id="${id}" data-relation="ADDON">추가</button>
    <div class="wb-plan" data-plan-for="${id}" hidden><p data-plan-rel="REPAY">재결제 안내</p><p data-plan-rel="ADDON">추가 안내</p>
    <label><input type="radio" class="wb-fork__pick" name="f${id}" value="SUCCEED" checked></label><label><input type="radio" class="wb-fork__pick discard" name="f${id}" value="DISCARD"></label>
    <p data-plan-when="SUCCEED">그대로</p><p data-plan-when="DISCARD">휴지통</p>${reason}
    <div class="wb-plan__acts"><button class="wb-plan-run" data-link-id="11" data-order-id="${id}">정리 실행</button><button class="wb-plan-close">닫기</button></div>
    <div class="wb-plan__done" hidden></div></div>`;
}

const RESULTS: [string, unknown][] = [
  ['붙였다', { order_id: 901, attached: 2, relation: 'REPAY', edit_url: '/edit/901', deposit: { new_amount: 1290850, verb: '바꾸기' },
    origin_alive: [{ external_order_no: '2026000000000001', product_order_count: 7, amount_total: 1156500 }, {}] }],
  ['추가결제로 붙였다', { order_id: 901, attached: 1, relation: 'ADDON', deposit: { verb: '그대로' } }],
  ['휴지통으로 보냈다', { order_id: 901, discarded: true, edit_url: '/edit/901', origin_alive: [] }],
  ['빈 답', null],
];

it.each(RESULTS)('정리를 마치고 남은 일을 보여 준다: %s', async (_name, data) => {
  const html = desk(plan('901') + plan('902'));
  const seen = await pressEach(html, `POST ${HOME}11/reconcile`, async (side) => {
    await side.click('.wb-attach[data-order-id="902"]');
    await side.click('.wb-attach.addon[data-order-id="901"]');
    await side.click('.wb-plan[data-plan-for="901"] .wb-plan-run');
  }, ok(data));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/reconcile {"fork":"SUCCEED","order_id":901,"reason":"","relation":"ADDON"}`]);
});

it('마친 카드를 닫으면 화면을 새로 받고, 안 마친 카드는 접기만 한다', async () => {
  const html = desk(plan('901'));
  const seen = await same({ html, answers: { [`POST ${HOME}11/reconcile`]: ok(RESULTS[0]?.[1]) } }, async (side) => {
    await side.click('.wb-attach');
    await side.click('.wb-plan-close');
    await side.click('.wb-attach');
    await side.click('.wb-plan-run');
    await side.click('.wb-plan__done .wb-plan-close');
  });
  expect(seen[seen.length - 1]).toBe('새로고침');
  await same({ html: html.replace('<div class="wb-plan__done" hidden></div>', ''), answers: { [`POST ${HOME}11/reconcile`]: ok({}) } },
    async (side) => { await side.click('.wb-attach'); await side.click('.wb-plan-run'); });
});

it('휴지통으로 보낼 때 까닭이 비면 막고, 그만두면 보내지 않는다', async () => {
  const html = desk(plan('901', '<input class="wb-plan-reason">'));
  const seen = await same({ html, confirms: [false, true], answers: { [`POST ${HOME}11/reconcile`]: ok({ discarded: true, order_id: 901 }) } }, async (side) => {
    await side.click('.wb-attach');
    await side.check('.wb-fork__pick.discard', true);
    await side.click('.wb-plan-run');
    await side.fill('.wb-plan-reason', ' 다시 받음 ');
    await side.click('.wb-plan-run');
    await side.click('.wb-plan-run');
  });
  expect(posts(seen)).toEqual([`${HOME}11/reconcile {"fork":"DISCARD","order_id":901,"reason":"다시 받음","relation":"REPAY"}`]);
});

const SEEK = desk(`<input id="wb-seek-q"><button id="wb-seek-run" data-link-id="11">찾기</button><div id="wb-seek-result">
  <button class="wb-seek-attach" data-link-id="11" data-order-id="901" data-relation="ADDON" data-customer="홍길동" data-deposit="추가 결제 1,000원">붙이기</button></div><div id="wb-seek-done" hidden></div>`);

it('찾은 목록을 그대로 넣고, 못 찾으면 못 찾았다고 알린다', async () => {
  for (const reply of ['<p>주문 하나</p>', ...REFUSALS.map(([, one]) => one)]) {
    const seen = await same({ html: SEEK, answers: { [`GET ${HOME}11/order-search`]: reply } }, async (side) => {
      await side.fill('#wb-seek-q', '홍길동 & 1');
      await side.click('#wb-seek-run');
    });
    expect(seen[0]).toContain('order-search?q=%ED%99%8D');
  }
  await same({ html: SEEK, answers: { [`GET ${HOME}11/order-search`]: '<p>주문 하나</p>' } }, (side) => side.key('#wb-seek-q', 'Enter'));
});

it.each([{ order_id: 901, attached: 2, edit_url: '/edit/901' }, {}, null])('찾은 주문에 붙인다: %j', async (data) => {
  const seen = await pressEach(SEEK, `POST ${HOME}11/attach`, (side) => side.click('.wb-seek-attach'), ok(data));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/attach {"order_id":901,"relation":"ADDON"}`]);
  await same({ html: SEEK, confirms: [false] }, (side) => side.click('.wb-seek-attach'));
  await same({ html: SEEK.replace('id="wb-seek-done"', ''), answers: { [`POST ${HOME}11/attach`]: ok(data) } }, (side) => side.click('.wb-seek-attach'));
});

const ghost = (cls: string, values: string): string => desk(`<div data-ghost-order-id="901"><button class="${cls}" data-order-id="901" ${values}>누름</button></div>`,
  modal('none', ''));

it.each([['', []], ['data-customer="홍길동" data-stage="실측" data-needs-reason="1"', [' 다시 받음 ']],
  ['data-needs-reason="1"', ['  ']], ['data-needs-reason="1"', [null]]])('남은 주문을 띠에서 휴지통으로 보낸다: %s %j', async (values, prompts) => {
  const seen = await pressEach(ghost('wb-ghost-discard', values), `POST ${HOME}ghost/901/discard`, (side) => side.click('.wb-ghost-discard'), ok({}), { prompts });
  expect(posts(seen['잘됨'] ?? [])).toHaveLength(prompts.length === 0 || prompts[0]?.trim() ? 1 : 0);
  await same({ html: ghost('wb-ghost-discard', values), confirms: [false], prompts: [null] }, (side) => side.click('.wb-ghost-discard'));
});

it('옆 창에서 휴지통으로 보낼 때는 화면의 칸에서 까닭을 읽는다', async () => {
  const html = desk('<input id="wb-pane-discard-reason"><button id="wb-pane-ghost-discard" data-order-id="901" data-customer="홍길동" data-needs-reason="1">휴지통</button>');
  const press = async (side: Side): Promise<void> => {
    await side.click('#wb-pane-ghost-discard');
    await side.fill('#wb-pane-discard-reason', ' 다시 받음 ');
    await side.click('#wb-pane-ghost-discard');
  };
  const seen = await pressEach(html, `POST ${HOME}ghost/901/discard`, press, ok({}));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}ghost/901/discard {"reason":"다시 받음"}`]);
  expect(posts(await same({ html, confirms: [false] }, press))).toEqual([]);
});

it.each([['wb-ghost-repay-expected', 'expected', 'repay-expected'], ['wb-ghost-repay-settled', 'settled', 'repay-settled']])(
  '%s: 표시하거나 되돌린다', async (cls, name, path) => {
    for (const value of ['1', '0']) {
      for (const text of [' 계좌 입금 ', '', null]) {
        await pressEach(ghost(cls, `data-${name}="${value}" data-customer="홍길동"`), `POST ${HOME}ghost/901/${path}`,
          (side) => side.click(`.${cls}`), ok({}), { prompts: [text] });
      }
      await same({ html: ghost(cls, `data-${name}="${value}"`), confirms: [false], prompts: [null] }, (side) => side.click(`.${cls}`));
    }
  },
);

it('번호가 없는 단추는 아무것도 하지 않는다', async () => {
  const empty = strip().replace(/data-link-id="21"/g, 'data-link-id=""') + ghost('wb-ghost-discard', '').replace('901', '').replace('data-order-id="901"', '');
  const seen = await same({ html: empty, answers: { [`POST ${HOME}21/cancel`]: QUEUED, [STATE]: DONE } }, async (side) => {
    for (const one of ['.wb-origin-open', '.wb-origin-act', '.wb-ghost-discard']) await side.click(one);
  });
  expect(seen).toEqual([]);
});

it.each(['cancel', 'return'])('줄을 고르지 않고 창의 단추만 누르면 보내지 않는다: %s', async (kind) => {
  const html = strip().replace(/ disabled>/g, '>');
  const seen = await same({ html, answers: { [STATE]: DONE } }, async (side) => {
    await side.fill(`#wb-origin-${kind}-reason`, 'INTENT_CHANGED', 'change');
    await side.click(`#wb-origin-${kind}-confirm`);
  });
  expect(posts(seen)).toEqual([]);
});
