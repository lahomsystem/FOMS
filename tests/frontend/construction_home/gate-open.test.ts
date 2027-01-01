import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { buttonOf, DONE_BUTTON, expectSame, good, READY, saved, STRUCTURED, VISIT } from './gate-support';
import type { Options } from './gate-support';

const name = '[data-foms-cgate-customer]';
const ROWS = {
  card: '<div class="fld-card" data-order-id="77"><b class="fld-card__name"> 홍길동 </b></div>',
  detail: '<div class="fld-detail" data-order-id="77"><b class="fld-card__name">김철수</b></div>',
  queue: '<div class="foms-queue-card-v2" data-order-id="77"><b class="foms-queue-card-v2__title">이영희</b></div>',
  pc: '<table><tr class="erp-main-row" data-order-id="77"><td data-label="고객"><span>홍길동 표</span></td></tr></table>',
  tablet: '<div class="foms-cwork-card" data-order-id="77"><b class="foms-cwork-card__name">김철수 태블릿</b></div>',
};
const { card, detail, queue, pc, tablet } = ROWS;

test.each([
  ['휴대폰 카드', tablet + pc + queue + detail + card, '홍길동'],
  ['현장 상세', tablet + pc + queue + detail, '김철수'],
  ['옛 휴대폰 카드', tablet + pc + queue, '이영희'],
  ['PC 표', tablet + pc, '홍길동 표'],
  ['태블릿 카드', tablet, '김철수 태블릿'],
  ['다른 주문만 있을 때', card.replace('77', '78'), '#77'],
  ['이름이 빈 카드', card.replace(' 홍길동 ', ' ') + detail, '#77'],
])('손님 이름을 정해진 차례로 찾는다: %s', async (_, rows, expected) => {
  await expectSame(async (world) => {
    await world.open();
    expect(need(world.sheet, name).textContent).toBe(expected);
  }, { rows });
});

test('남은 시공은 서버가 실어 준 글을 보이고, 없으면 감춘다', async () => {
  const rows = '<div data-remaining-construction="남은 시공: 12/20 붙박이장" data-order-id="77"></div>';
  await expectSame(async (world) => {
    await world.open();
    const line = need(world.sheet, '[data-foms-cgate-remaining]');
    expect([line.textContent, line.hidden]).toEqual(['남은 시공: 12/20 붙박이장', false]);
    world.keep();
    world.server.on('GET /api/orders/78/structured', () => saved(null));
    await world.open('78');
    expect([line.textContent, line.hidden]).toEqual(['', true]);
  }, { rows });
});

test('분할시공이면 제목과 사진 줄에 몇 차인지 적고, 다른 주문을 열면 원래 글로 돌아온다', async () => {
  const rows = '<div class="fld-card" data-order-id="77" data-split-round="2"></div><div class="fld-card" data-order-id="78"></div>';
  await expectSame(async (world) => {
    const words = (): (string | null)[] => ['.foms-cgate-sheet__title', '.foms-cgate-group--after .foms-cgate-group__title'].map((place) => need(world.sheet, place).textContent);
    await world.open();
    expect(words()).toEqual(['2차 시공 완료 준비', '2차 시공 사진']);
    world.keep();
    world.server.on('GET /api/orders/78/structured', () => saved(null));
    await world.open('78');
    expect(words()).toEqual(['시공 완료 준비', '시공 후 사진']);
  }, { rows });
});

test.each([
  ['Mozilla/5.0 (Linux; Android 14)', 'image/*,video/*,application/x-foms-gallery'],
  ['Mozilla/5.0 (iPhone)', 'image/*,video/*'],
])('안드로이드에서만 앨범 형식을 섞는다: %s', async (userAgent, accept) => {
  await expectSame(async (world) => {
    await world.open();
    const inputs = Array.from(world.sheet.querySelectorAll('[data-foms-cgate-album]'), (input) => input.getAttribute('accept'));
    expect(inputs).toEqual([accept, accept]);
  }, { userAgent });
});

test.each([
  ['하나도 없음', {}, '시공 후 사진 2장을 더 올리고 고객 서명을 받아 주세요.', true],
  ['사진 한 장', { after: [1], before: [5] }, '시공 후 사진 1장을 더 올리고 고객 서명을 받아 주세요.', true],
  ['서명만', { signature_att_id: 9 }, '시공 후 사진 2장 더 올려 주세요.', true],
  ['한 장과 서명', { after: [1], signature_att_id: 9 }, '시공 후 사진 1장 더 올려 주세요.', true],
  ['사진만', { after: [1, 2, 3] }, '고객 서명을 받아 주세요.', true],
  ['다 됨', READY, '다 됐습니다. 시공 완료를 눌러 주세요.', false],
])('올려 둔 증빙대로 단추와 안내 글을 맞춘다: %s', async (_, evidence, text, disabled) => {
  const { signals } = await expectSame(async (world) => {
    await world.open();
    expect(need(world.sheet, '[data-foms-cgate-status]').textContent).toBe(text);
    expect(buttonOf(world).disabled).toBe(disabled);
  }, { setup: (server) => {
    server.on(STRUCTURED, () => saved(evidence));
    server.on('GET /api/orders/77/attachments', () => json({ success: true, attachments: [{ id: 1, view_url: '/v/1', filename: '하나.jpg' }] }));
  } });
  const { after = [], signature_att_id: signature } = evidence as { after?: number[]; signature_att_id?: number };
  expect(signals).toEqual([['foms:cgate-evidence', { orderId: '77', afterCount: after.length, signed: Boolean(signature) }]]);
});

test.each<[string, Options['setup']]>([
  ['끊김', (server) => server.on(STRUCTURED, () => cut)],
  ['거절', (server) => server.on(STRUCTURED, () => json({ success: false, structured_data: { construction: { evidence: READY } } }, 403))],
  ['받아들이지 않음', (server) => server.on(STRUCTURED, () => json({ success: false, structured_data: { construction: { evidence: READY } } }))],
  ['성공 표시가 없음', (server) => server.on(STRUCTURED, () => json({ structured_data: { construction: { evidence: READY } } }))],
  ['로그인 화면', (server) => server.on(STRUCTURED, () => page(200))],
  ['내용이 빔', (server) => server.on(STRUCTURED, () => json({ success: true, structured_data: null }))],
])('증빙을 못 불러오면 하나도 없는 것으로 두고 조용히 시작한다: %s', async (_, setup) => {
  const { signals } = await expectSame(async (world) => { await world.open(); expect(buttonOf(world).disabled).toBe(true); }, { setup });
  expect(signals).toEqual([]);
});

test('시공 칸이 비었어도 0장으로 알린다', async () => {
  const { signals } = await expectSame((world) => world.open(), { setup: (server) => server.on(STRUCTURED, () => json({ success: true, structured_data: {} })) });
  expect(signals).toHaveLength(1);
});

test('다시 열면 앞 주문의 글과 사진을 지운다', async () => {
  await expectSame(async (world) => {
    await world.open();
    need<HTMLTextAreaElement>(world.sheet, '[data-foms-cgate-note]').value = '문 앞에 두었음';
    need(world.sheet, '[data-foms-cgate-thumbs="after"]').innerHTML = '<span>사진</span>';
    world.keep();
    world.server.on('GET /api/orders/78/structured', () => saved(null));
    await world.open('78');
    expect(need(world.sheet, '[data-foms-cgate-thumbs="after"]').children).toHaveLength(0);
  }, { setup: (server) => server.on(STRUCTURED, () => saved({ signature_att_id: 9 })) });
});

test('주문 번호가 비었거나 창이 없는 화면이면 아무 일도 하지 않는다', async () => {
  const { requests } = await expectSame(async (world) => {
    await world.open('');
    world.sheet.remove();
    await world.open();
    await world.fire(document, 'keydown', { key: 'Escape' });
  });
  expect(requests).toEqual([]);
});

test('닫기 단추와 뒤 배경, Escape 로 닫는다', async () => {
  await expectSame(async (world) => {
    for (const close of ['.foms-cgate-sheet__close', '.foms-cgate-sheet__backdrop']) {
      await world.open();
      expect(document.body.className).toBe('foms-cgate-open');
      world.keep();
      await world.tap(close);
      expect(world.sheet.hidden).toBe(true);
      world.keep();
    }
    await world.open();
    await world.fire(document, 'keydown', { key: 'Enter' });
    expect(world.sheet.hidden).toBe(false);
    await world.fire(document, 'keydown', { key: 'Escape' });
    expect([world.sheet.hidden, document.body.className]).toEqual([true, '']);
  });
});

const SPLIT = '<div data-visit-date="2026-12-16" data-order-id="77"></div>';
const items = (...prechecks: boolean[]) => good({ split: true, items: prechecks.map((precheck, i) => ({ ref: `i${i}`, name: `제품 ${i}`, precheck })) });

test('나눠 시공하는 주문은 고른 제품에 따라 단추 글과 켜짐이 바뀐다', async () => {
  await expectSame(async (world) => {
    await world.open();
    expect(buttonOf(world).textContent).toBe('오늘 시공 끝 — 남은 제품 1개');
    expect(world.sheet.querySelector('.foms-cgate-sign')?.nextElementSibling?.className).toBe('foms-visit-items');
    world.keep();
    const [first, second] = Array.from(world.sheet.querySelectorAll<HTMLInputElement>('[data-foms-visit-item]'));
    if (!first || !second) throw new Error('제품 두 줄이 있어야 합니다.');
    first.checked = false;
    await world.fire(first, 'change');
    expect(buttonOf(world).disabled).toBe(true);
    expect(need(world.sheet, '[data-foms-cgate-status]').textContent).toBe('오늘 끝낸 제품을 골라 주세요.');
    world.keep();
    first.checked = true;
    second.checked = true;
    await world.fire(second, 'change');
    expect([buttonOf(world).textContent, buttonOf(world).disabled]).toEqual(['시공 완료', false]);
  }, { rows: SPLIT, setup: (server) => { server.on(STRUCTURED, () => saved(READY)); server.on('GET /api/orders/77/attachments', () => cut); server.on(VISIT, () => items(true, false)); } });
});

test('제품 목록을 읽는 동안에는 완료를 막고, 그사이 다른 주문을 열면 늦은 답을 버린다', async () => {
  const slow = [delayed(), delayed()];
  let turn = 0;
  await expectSame(async (world) => {
    const late = slow[turn++];
    if (!late) throw new Error('답이 모자랍니다.');
    world.server.on(VISIT, () => late.reply);
    await world.open();
    expect(need<HTMLButtonElement>(world.sheet, DONE_BUTTON).disabled).toBe(true);
    world.keep();
    world.server.on('GET /api/orders/78/structured', () => saved(null));
    await world.open('78');
    late.send(items(true));
    await world.wait(0);
    expect(world.sheet.querySelector('[data-foms-visit-items]')).toBeNull();
  }, { rows: SPLIT, setup: (server) => { server.on(STRUCTURED, () => saved(READY)); server.on('GET /api/orders/77/attachments', () => cut); } });
});
