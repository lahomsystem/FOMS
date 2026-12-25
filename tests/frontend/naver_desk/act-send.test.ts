/** 한 주문 또는 여러 주문을 보내는 일. 두 번 나가거나 다른 주문에 나가면 되돌릴 수 없다. */

import { expect, it } from 'vitest';
import { DONE, HOME, PAGE, QUEUED, REFUSALS, STATE, desk, modal, ok, page, posts, pressEach } from './parts';
import { same, type Reply } from './twin';

const CONFIRM = desk('', modal('wb-modal-confirm', '<button id="wb-confirm-submit" data-link-id="11">보내기</button>'));
const DISPATCH = desk('', modal('wb-modal-dispatch', '<button id="wb-dispatch-confirm" data-link-id="11">보내기</button>'));

it('발주확인은 한 번만 보내고 끝나면 화면을 새로 받는다', async () => {
  const seen = await pressEach(CONFIRM, `POST ${HOME}11/fulfillment`, (side) => side.click('#wb-confirm-submit'));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/fulfillment {"action":"confirm"}`]);
  expect(seen['잘됨']).toContain('창 닫기 wb-modal-confirm');
  expect(seen['까닭을 준 거절']).toContain('알림 이미 보냈습니다.');
});

it('발송처리도 같다', async () => {
  const seen = await pressEach(DISPATCH, `POST ${HOME}11/fulfillment`, (side) => side.click('#wb-dispatch-confirm'));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/fulfillment {"action":"dispatch"}`]);
});

it('다시 읽기는 묻지 않고 보낸다', async () => {
  const seen = await pressEach(desk('<button id="wb-refresh" data-link-id="11">다시 읽기</button>'), `POST ${HOME}11/refresh`,
    (side) => side.click('#wb-refresh'));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/refresh {}`]);
  expect((seen['잘됨'] ?? []).some((line) => line.startsWith('물음'))).toBe(false);
});

it('주문 번호가 없거나 숫자가 아닌 단추는 아무것도 보내지 않는다', async () => {
  for (const id of ['', '../x', '0']) {
    const html = CONFIRM.replace('data-link-id="11">보내기', `data-link-id="${id}">보내기`);
    const seen = await same({ html, answers: { [`POST ${HOME}0/fulfillment`]: 'cut' } }, (side) => side.click('#wb-confirm-submit'));
    if (id !== '0') expect(posts(seen)).toEqual([]);
  }
});

it.each<[string, Reply[]]>([
  ['실패했다고 온다', [ok({ rev: 'b', last_error: '재고 없음', last_error_at: '9', action_label: '발주확인', sync_at: '1' })]],
  ['누르기 전의 실패만 있다', [ok({ rev: 'b', last_error: '옛 실패', last_error_at: '', sync_at: '2' })]],
  ['끝났지만 다시 읽기가 늦다', [ok({ rev: 'b', sync_at: '1' }), ok({ rev: 'b', sync_at: '1' }), ok({ rev: 'b', sync_at: '2' })]],
  ['끝났지만 다시 읽기가 안 온다', [ok({ rev: 'b', sync_at: '1' })]],
  ['끝내 안 온다', [ok({ rev: 'a', sync_at: '1' })]],
  ['묻는 것이 자꾸 끊긴다', ['cut']],
  ['서버가 넘어진다', [{ status: 500, html: '오류' }]],
])('보낸 뒤 %s', async (_name, states) => {
  const seen = await same({ html: CONFIRM, answers: { [`POST ${HOME}11/fulfillment`]: QUEUED, [STATE]: states, [PAGE]: page(CONFIRM) } },
    async (side) => { await side.click('#wb-confirm-submit'); await side.wait(3000); await side.wait(50000); });
  expect(posts(seen)).toHaveLength(1);
});

it('주문 만들기는 새 탭에 열고 화면을 새로 받는다', async () => {
  const html = desk('<button id="wb-create-order" data-link-id="11">주문 만들기</button>');
  const seen = await pressEach(html, `POST ${HOME}11/create-order`, (side) => side.click('#wb-create-order'), ok({ edit_url: '/edit/901' }));
  expect(seen['잘됨']).toEqual(expect.arrayContaining(['새 탭 /edit/901 _blank noopener', '새로고침']));
  expect(seen['끊김']).not.toContain('새로고침');
  await pressEach(html, `POST ${HOME}11/create-order`, (side) => side.click('#wb-create-order'), ok({}));
});

it('확인 완료는 함께 결제한 것을 모두 보내고, 하나라도 거절당하면 멈춘다', async () => {
  const html = desk('<button id="wb-review-done" data-link-ids="11,x,14">확인</button>');
  const press = async (second: Reply, after: Reply) => same({
    html, url: `${HOME}triage?tab=todo&link_id=11`,
    answers: { [`POST ${HOME}11/review`]: ok({}), [`POST ${HOME}14/review`]: second, [PAGE]: after },
  }, (side) => side.click('#wb-review-done'));
  expect(posts(await press(ok({}), page(html)))).toEqual([`${HOME}11/review {}`, `${HOME}14/review {}`]);
  for (const [, reply] of REFUSALS) await press(reply, page(html));
  const lost = await press(ok({}), '<title>로그인</title>');
  expect(lost.some((line) => line.startsWith('이동'))).toBe(true);
  await same({ html: html.replace('11,x,14', '') }, (side) => side.click('#wb-review-done'));
});

const DETACH = desk('<button id="wb-detach" data-link-id="11">되돌리기</button>');
const UNDO = desk('<button id="wb-detach" data-link-id="11" data-undo-create="1" data-needs-reason="1" data-order-id="901">되돌리기</button>');

it('붙인 것을 되돌릴 때 묻고, 그만두면 보내지 않는다', async () => {
  await pressEach(DETACH, `POST ${HOME}11/detach`, (side) => side.click('#wb-detach'), ok({}));
  expect(posts(await same({ html: DETACH, confirms: [false] }, (side) => side.click('#wb-detach')))).toEqual([]);
});

it.each([[' 잘못 만듦 ', 1], ['  ', 0], [null, 0]])('만든 주문을 되돌릴 때 까닭으로 %j 을 적으면', async (text, count) => {
  const seen = await same({ html: UNDO, prompts: [text], answers: { [`POST ${HOME}11/detach`]: ok({}) } }, (side) => side.click('#wb-detach'));
  expect(posts(seen)).toHaveLength(count);
  if (count) expect(posts(seen)[0]).toContain('"reason":"잘못 만듦"');
});

it('실패 알림을 닫으면 우리 기록만 지운다', async () => {
  await pressEach(desk('<button class="wb-ack" data-link-id="11">닫기</button>'), `POST ${HOME}11/fulfillment-clear`,
    (side) => side.click('.wb-ack'), ok({}));
});

it('실패한 주문은 실패했던 그 작업으로만 다시 보낸다', async () => {
  const html = desk('<button id="wb-retry-failed" data-link-ids="11:confirm,12:dispatch,13:cancel,x:confirm">다시</button><p id="wb-retry-note"></p>');
  for (const reply of [ok({}), ...REFUSALS.map(([, one]) => one)]) {
    const seen = await same({ html, answers: { [`POST ${HOME}11/fulfillment`]: ok({}), [`POST ${HOME}12/fulfillment`]: reply, [PAGE]: page(html) } },
      async (side) => { await side.click('#wb-retry-failed'); await side.wait(16000); });
    expect(posts(seen)).toEqual([`${HOME}11/fulfillment {"action":"confirm"}`, `${HOME}12/fulfillment {"action":"dispatch"}`]);
  }
  await same({ html: html.replace('11:confirm,12:dispatch,', '') }, (side) => side.click('#wb-retry-failed'));
});

const BULK = desk('', `<span id="wb-visible"></span><div id="wb-bulk"><input type="checkbox" id="wb-pick-all"><b id="wb-pick-all-n"></b><b id="wb-bulk-n"></b>
  <span id="wb-bulk-note"></span><button id="wb-bulk-submit">보내기</button><button id="wb-bulk-clear">지우기</button></div>
  ${modal('wb-modal-bulk', '<b id="wb-bulk-count"></b><b id="wb-bulk-items"></b><b id="wb-bulk-names"></b><button id="wb-bulk-confirm">보내기</button>')}`);
const PROGRESS = `GET ${HOME}triage/fulfillment-progress`;

it('고르지 않았으면 아무 주문도 보내지 않는다', async () => {
  expect(posts(await same({ html: BULK }, (side) => side.click('#wb-bulk-confirm')))).toEqual([]);
});

it.each<[string, Reply, Reply[]]>([
  ['모두 끝난다', ok({}), [ok({ place_pending: 5 }), ok({ place_pending: 2, failed_links: 0 }), ok({ place_pending: 0 })]],
  ['몇은 실패한다', ok({}), [ok({ place_pending: 5 }), ok({ place_pending: 2, failed_links: 1 }), ok({ place_pending: 0, failed_links: 1 })]],
  ['하나를 거절당한다', { status: 409, body: { success: false, error: '이미 보냈습니다.' } }, [ok({ place_pending: 0 })]],
  ['묻는 것이 끊겼다가 온다', ok({}), ['cut', { status: 500, html: '' }, ok({ place_pending: 0 })]],
  ['끝내 안 끝난다', ok({}), [ok({ place_pending: 5 })]],
])('여러 주문을 보낸다: %s', async (_name, second, progress) => {
  const seen = await same({ html: BULK, answers: {
    [`POST ${HOME}11/fulfillment`]: ok({}), [`POST ${HOME}12/fulfillment`]: second, [PROGRESS]: progress, [PAGE]: page(BULK),
  } }, async (side) => {
    for (const at of [11, 12]) await side.check(`.wb-pick[data-group-id="${at}"]`, true);
    await side.click('#wb-bulk-confirm');
    for (const ms of [3500, 3000, 3000, 85000]) await side.wait(ms);
  });
  expect(posts(seen)).toHaveLength(2);
});

it('모두 거절당해도 남은 것이 없는지 한 번 확인한다', async () => {
  const no: Reply = { status: 409, body: { success: false, error: '이미 보냈습니다.' } };
  const seen = await same({ html: BULK, answers: { [`POST ${HOME}11/fulfillment`]: no, [`POST ${HOME}12/fulfillment`]: no, [PAGE]: page(BULK) } }, async (side) => {
    for (const at of [11, 12]) await side.check(`.wb-pick[data-group-id="${at}"]`, true);
    await side.click('#wb-bulk-confirm');
    await side.wait(3500);
  });
  expect(seen.filter((line) => line.includes('fulfillment-progress'))).toHaveLength(1);
});

it('고른 것을 모두 지운다', async () => {
  await same({ html: BULK }, async (side) => { await side.check('.wb-pick[data-group-id="11"]', true); await side.click('#wb-bulk-clear'); });
  await same({ html: BULK, answers: { [STATE]: DONE } }, async (side) => { await side.check('#wb-pick-all', true); await side.check('#wb-pick-all', false); });
});

it('어느 집인지 모르는 되돌리기 단추는 보내지 않는다', async () => {
  const html = desk('<button id="wb-detach" data-link-id="">되돌리기</button>');
  expect(await same({ html }, (side) => side.click('#wb-detach'))).toEqual([]);
});
