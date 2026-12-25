/** 취소 · 반품 · 승인. 환불이 나가는 일이라 보내는 것과 막는 것이 옛 화면과 똑같아야 한다. */

import { expect, it } from 'vitest';
import { HOME, PAGE, QUEUED, REFUSALS, STATE, DONE, desk, modal, ok, page, posts, pressEach } from './parts';
import { same, type Side } from './twin';

const REASONS = (id: string): string => `<select id="${id}"><option value=""></option><option value="INTENT_CHANGED">마음이 바뀜</option></select>`;

function box(id: string, values: Record<string, string>, text = ''): string {
  const data = Object.entries(values).map(([name, value]) => `data-${name}="${value}"`).join(' ');
  return `<input type="checkbox" class="wb-scope-pick" value="${id}" ${data} ${text}><em class="wb-scope__note" data-po-note="${id}"></em>`;
}

function scope(kind: string): string {
  return `<div id="wb-${kind}-scope" data-wb-scope="${kind}" data-link-id="11">${box('1', { sendable: '1', auto: '0' }, 'checked')}
    ${box('2', { sendable: '1', auto: '1' }, 'checked disabled')}${box('3', { sendable: '0', auto: '0' })}${box('4', { sendable: '1', auto: '0' })}
    <b id="wb-${kind}-selected-count"></b><b id="wb-${kind}-selected-list"></b><b id="wb-${kind}-auto-count"></b><b id="wb-${kind}-rest-count"></b>
    <p id="wb-${kind}-scope-auto"></p><p id="wb-${kind}-scope-error" hidden></p></div>`;
}

const cancel = (inside = ''): string => desk('', modal('wb-modal-cancel',
  `${REASONS('wb-cancel-reason')}<input id="wb-cancel-detail">${inside}<button id="wb-cancel-confirm" data-link-id="11">취소</button>`));
const giveBack = (inside = ''): string => desk('', modal('wb-modal-return', `${REASONS('wb-return-reason')}<input id="wb-return-detail">
  <input type="checkbox" id="wb-return-approve"><p id="wb-return-approve-warn" hidden></p>${inside}<button id="wb-return-confirm" data-link-id="11">반품</button>`));

async function fillIn(side: Side, kind: string): Promise<void> {
  await side.fill(`#wb-${kind}-reason`, 'INTENT_CHANGED', 'change');
  await side.fill(`#wb-${kind}-detail`, '손님이 부탁함');
}

it('취소는 고른 까닭과 함께 한 번만 나간다', async () => {
  const seen = await pressEach(cancel(), `POST ${HOME}11/cancel`, async (side) => { await fillIn(side, 'cancel'); await side.click('#wb-cancel-confirm'); });
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/cancel {"detail":"손님이 부탁함","reason":"INTENT_CHANGED"}`]);
});

it('까닭을 고르지 않으면 취소도 반품도 나가지 않는다', async () => {
  expect(await same({ html: cancel() }, (side) => side.click('#wb-cancel-confirm'))).toEqual(['알림 취소 사유를 고르세요.']);
  expect(await same({ html: giveBack() }, (side) => side.click('#wb-return-confirm'))).toEqual(['알림 반품 사유를 고르세요.']);
});

it.each([true, false])('반품은 승인을 켰을 때만 환불까지 간다: %s', async (approve) => {
  const seen = await pressEach(giveBack(), `POST ${HOME}11/return`, async (side) => {
    await fillIn(side, 'return');
    await side.check('#wb-return-approve', approve);
    await side.click('#wb-return-confirm');
  });
  expect(posts(seen['잘됨'] ?? [])[0]).toContain(`"approve":${String(approve)}`);
});

it('승인 칸이 없는 화면에서는 승인하지 않는다', async () => {
  const html = giveBack().replace('<input type="checkbox" id="wb-return-approve">', '');
  const seen = await same({ html, answers: { [`POST ${HOME}11/return`]: QUEUED, [STATE]: DONE, [PAGE]: page(html) } },
    async (side) => { await fillIn(side, 'return'); await side.click('#wb-return-confirm'); });
  expect(posts(seen)[0]).toContain('"approve":false');
});

const PLAN = { ok: true, todo: ['1', '4'], auto_added: ['4'], rows: [1, 2, 3, 4] };

it.each(['cancel', 'return'])('%s: 고른 상품주문만 보내고, 하나도 안 고르면 막는다', async (kind) => {
  const html = kind === 'cancel' ? cancel(scope(kind)) : giveBack(scope(kind));
  const answers = { [`GET ${HOME}11/claim-plan`]: ok(PLAN), [`POST ${HOME}11/${kind}`]: QUEUED, [STATE]: DONE, [PAGE]: page(html) };
  const seen = await same({ html, answers }, async (side) => {
    await fillIn(side, kind);
    await side.click(`#wb-${kind}-confirm`);
  });
  expect(posts(seen)[0]).toContain('"product_order_ids":["1"]');
  const none = await same({ html, answers }, async (side) => {
    await fillIn(side, kind);
    await side.check('.wb-scope-pick[value="1"]', false);
    await side.click(`#wb-${kind}-confirm`);
  });
  expect(posts(none)).toEqual([]);
});

it.each([
  ['저절로 들어간 것이 바뀐다', PLAN],
  ['보낼 수 없다', { ok: false, message: '대상 상품주문을 고르세요', todo: [], auto_added: [], rows: [] }],
  ['까닭 없이 못 보낸다', { ok: false, todo: [1] }],
  ['모양이 다른 답', { ok: true }],
  ['저절로 들어간 것이 모두 풀린다', { ok: true, todo: [1], auto_added: [] }],
])('고른 것이 바뀌면 안내를 다시 그린다: %s', async (_name, plan) => {
  for (const kind of ['cancel', 'return']) {
    const html = kind === 'cancel' ? cancel(scope(kind)) : giveBack(scope(kind));
    const seen = await same({ html, answers: { [`GET ${HOME}11/claim-plan`]: ok(plan) } }, (side) => side.check('.wb-scope-pick[value="4"]', true));
    expect(seen[0]).toContain(`claim-plan?action=${kind}&po=1%2C4`);
  }
});

it('안내를 못 받으면 확인 단추를 잠근 채 둔다', async () => {
  for (const [, reply] of REFUSALS) {
    await same({ html: cancel(scope('cancel')), answers: { [`GET ${HOME}11/claim-plan`]: reply } }, (side) => side.check('.wb-scope-pick[value="4"]', true));
  }
});

it.each([['cancel', '취소 승인'], ['return', '반품 승인']])('손님이 낸 %s 를 받아들인다', async (kind) => {
  const html = desk('', modal(`wb-modal-${kind}-approve`, `<button id="wb-${kind}-approve-confirm" data-link-id="11">승인</button>`));
  const seen = await pressEach(html, `POST ${HOME}11/${kind}-approve`, (side) => side.click(`#wb-${kind}-approve-confirm`));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/${kind}-approve {}`]);
});

it.each(['cancel', 'return'])('정리 카드에서 옛 결제의 %s 를 받아들이면 결과를 그 단추에 적는다', async (kind) => {
  const html = desk(`<div class="wb-plan"><button class="wb-plan-approve" data-kind="${kind}" data-link-id="21">승인</button>
    <button class="wb-plan-approve" data-kind="other" data-link-id="21">다른 것</button></div>`,
  modal('wb-modal-plan-approve', `<button class="wb-plan-approve-confirm" data-kind="${kind}" data-link-id="21">확인</button>`));
  const seen = await pressEach(html, `POST ${HOME}21/${kind}-approve`, (side) => side.click('.wb-plan-approve-confirm'));
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}21/${kind}-approve {}`]);
});

const FILLS = (manage: string): string => `<div id="wb-reject-fills" data-version="3" data-can-manage="${manage}"><span class="wb-reject__chip">
  <button class="wb-reject-fill" data-label="제작" data-text="제작을 시작했습니다.">제작</button><button class="wb-reject-drop" data-label="제작">×</button></span>
  <span class="wb-reject__chip"><button class="wb-reject-fill" data-label="출고" data-text="이미 출고했습니다.">출고</button></span></div>`;
const reject = (manage = '1', fills = FILLS(manage)): string => desk('', modal('wb-modal-return-reject', `<textarea id="wb-reject-reason"></textarea>
  <p id="wb-reject-echo" hidden></p><input id="wb-reject-name"><button id="wb-reject-save">저장</button>${fills}
  <button id="wb-reject-confirm" data-link-id="11">거부</button>`));

it('반품 거부는 적은 말을 그대로 보내고, 비었으면 보내지 않는다', async () => {
  const seen = await pressEach(reject(), `POST ${HOME}11/return-reject`, async (side) => {
    await side.click('.wb-reject-fill');
    await side.fill('#wb-reject-reason', ' 제작을 시작했습니다. ');
    await side.click('#wb-reject-confirm');
  });
  expect(posts(seen['잘됨'] ?? [])).toEqual([`${HOME}11/return-reject {"reason":"제작을 시작했습니다."}`]);
  expect(posts(await same({ html: reject() }, (side) => side.click('#wb-reject-confirm')))).toEqual([]);
});

it.each(['1', ''])('자주 쓰는 까닭을 저장하고 지운다. 고칠 수 있는 사람: "%s"', async (manage) => {
  const route = `POST ${HOME}reject-templates`;
  const saved = ok({ templates: [{ label: '제작', text: '새 말' }, {}], version: 4 });
  const press = async (side: Side): Promise<void> => {
    await side.click('#wb-reject-save');
    await side.fill('#wb-reject-reason', '새 말');
    await side.click('#wb-reject-save');
    await side.fill('#wb-reject-name', '제작');
    await side.click('#wb-reject-save');
  };
  const seen = await pressEach(reject(manage), route, press, saved);
  expect(posts(seen['잘됨'] ?? [])[0]).toContain('"version":3');
  await pressEach(reject(manage), route, press, ok(null));
});

it('목록에서 지울 때 한 번 묻고, 마지막 하나는 지우지 않는다', async () => {
  const route = `POST ${HOME}reject-templates`;
  const left = ok({ templates: [{ label: '출고', text: '이미 출고했습니다.' }], version: 4 });
  const seen = await pressEach(reject(), route, (side) => side.click('.wb-reject-drop'), left);
  expect(posts(seen['잘됨'] ?? [])).toHaveLength(1);
  expect(posts(await same({ html: reject(), confirms: [false] }, (side) => side.click('.wb-reject-drop')))).toEqual([]);
  const one = reject('1', FILLS('1').replace(/<span class="wb-reject__chip"><button class="wb-reject-fill" data-label="출고"[\s\S]*?<\/span>/, ''));
  expect(posts(await same({ html: one }, (side) => side.click('.wb-reject-drop')))).toEqual([]);
});

it('어느 집인지 모르면 보내지 않는다', async () => {
  const forms: [string, 'cancel' | 'return'][] = [[cancel(), 'cancel'], [giveBack(), 'return']];
  for (const [html, kind] of forms) {
    const seen = await same({ html: html.replace(`confirm" data-link-id="11"`, 'confirm"') }, async (side) => { await fillIn(side, kind); await side.click(`#wb-${kind}-confirm`); });
    expect(seen).toEqual([]);
  }
  const plan = desk('<button class="wb-plan-approve-confirm" data-kind="cancel">확인</button>');
  expect(await same({ html: plan }, (side) => side.click('.wb-plan-approve-confirm'))).toEqual([]);
});

it('저장하는 동안 한 번 더 눌러도 한 번만 저장한다', async () => {
  const saved = ok({ templates: [{ label: '제작', text: '새 말' }], version: 4 });
  const seen = await same({ html: reject(), answers: { [`POST ${HOME}reject-templates`]: saved } }, async (side) => {
    await side.fill('#wb-reject-reason', '새 말');
    await side.fill('#wb-reject-name', '제작');
    document.querySelector<HTMLButtonElement>('#wb-reject-save')?.click();
    await side.click('#wb-reject-save');
    await side.wait(100);
  });
  expect(posts(seen)).toHaveLength(1);
});

it('거부 창에 없는 칸이 있어도 멈추지 않는다', async () => {
  const saved = ok({ templates: [{ label: '제작', text: '새 말' }], version: 4 });
  const pages = [
    reject().replace('data-text="제작을 시작했습니다."', 'data-text=""'),
    reject().replace('<textarea id="wb-reject-reason"></textarea>', ''),
    reject().replace('<p id="wb-reject-echo" hidden></p>', ''),
    reject('1', ''),
  ];
  for (const html of pages) {
    await same({ html, answers: { [`POST ${HOME}reject-templates`]: saved } }, async (side) => {
      if (html.includes('id="wb-reject-reason"')) await side.fill('#wb-reject-reason', '먼저 적은 말');
      if (html.includes('wb-reject-fill"')) await side.click('.wb-reject-fill');
      await side.fill('#wb-reject-name', '제작');
      await side.click('#wb-reject-save');
      await side.wait(100);
      side.snap('끝');
    });
  }
});
