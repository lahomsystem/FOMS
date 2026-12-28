import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { expectSame, read, runNew } from './work-screen';
import type { World } from './work-screen';

const START = 'POST /api/orders/12/construction/start';
const FAIL = 'POST /api/orders/12/construction/fail';
const ASKED = '물음 시공을 시작하시겠습니까? (로그가 기록됩니다)';
const JSON_POST = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' } };
const start = (world: World): Promise<void> => world.act('startConstruction');

async function fail(world: World): Promise<void> {
  await world.act('constructionFail');
  await world.tap('[data-foms-reason-option="site_issue"]');
  world.fill('[data-foms-reason-detail]', '문이 안 맞음');
  await world.tap('[data-foms-reason-submit]');
}

test('시공 시작은 한 번 묻고 본문 없이 보낸 뒤 알리고 새로 고친다', async () => {
  const { requests, steps } = await expectSame(start, { setup: (server) => server.on(START, () => json({ success: true, message: '시공을 시작했습니다.' })) });
  expect(requests).toEqual([{ url: '/api/orders/12/construction/start', ...JSON_POST, body: undefined }]);
  expect(steps).toEqual([ASKED, '알림 시공을 시작했습니다.', '새로 고침']);
});

test('시작을 묻는 창에서 취소하면 아무것도 보내지 않는다', async () => {
  const { requests, steps } = await expectSame(start, { declines: true });
  expect([requests, steps]).toEqual([[], [ASKED]]);
});

test.each<[string, Reply, string]>([
  ['message 가 있는 400', () => json({ success: false, message: '시공일이 없습니다.', error: '다른 글' }, 400), '오류: 시공일이 없습니다.'],
  ['error 만 있는 409', () => json({ success: false, error: '재시공 중입니다.' }, 409), '오류: 재시공 중입니다.'],
  ['까닭 없는 403', () => json({ success: false }, 403), '오류: 시공 시작에 실패했습니다.'],
  ['JSON 이 아닌 답', () => page(502), '처리 중 오류가 발생했습니다.'],
  ['빈 답', () => json(null), '처리 중 오류가 발생했습니다.'],
  ['끊김', () => cut, '처리 중 오류가 발생했습니다.'],
])('시작하지 못하면 까닭만 알린다: %s', async (_, reply, text) => {
  const { steps } = await expectSame(start, { setup: (server) => server.on(START, reply) });
  expect(steps).toEqual([ASKED, `알림 ${text}`]);
});

test('관리자가 까닭을 적고 그대로 진행하면 그 답을 따른다', async () => {
  const { overrides, steps } = await expectSame(start, {
    setup: (server) => server.on(START, () => json({ success: false, code: 'STAGE_BLOCKED', error: '아직 생산 중입니다.' }, 409)),
    override: () => ({ retried: true, data: { success: true, message: '관리자가 시작했습니다.' } }),
  });
  expect(overrides).toEqual([{
    url: '/api/orders/12/construction/start', method: 'POST', headers: { 'Content-Type': 'application/json' }, body: {}, code: 'STAGE_BLOCKED', message: '아직 생산 중입니다.',
  }]);
  expect(steps.slice(1)).toEqual(['알림 관리자가 시작했습니다.', '새로 고침']);
});

test.each<[string, unknown]>([['창을 닫음', { retried: false }], ['관리자가 아님', null]])('강제 진행을 하지 않으면(%s) 처음 까닭을 알린다', async (_, answer) => {
  const { steps } = await expectSame(start, {
    setup: (server) => server.on(START, () => json({ success: false, message: '권한이 없습니다.' }, 403)), override: () => answer,
  });
  expect(steps.slice(1)).toEqual(['알림 오류: 권한이 없습니다.']);
});

test('답이 오기 전에 두 번 누르거나 화면을 떠났다 돌아와도 옛것과 같다', async () => {
  let late = delayed();
  const { requests, steps } = await expectSame(async (world) => {
    late = delayed();
    world.server.on(START, () => late.reply);
    await start(world);
    await start(world);
    await world.leave();
    await world.comeBack();
    late.send(json({ success: true, message: '시작' }));
    await world.settle();
  });
  expect(requests).toHaveLength(2);
  expect(steps.filter((step) => step === '새로 고침')).toHaveLength(2);
});

test('시공 불가는 고른 까닭과 적은 글을 보내고, 끝나면 알린 뒤 새로 고친다', async () => {
  const { requests, steps } = await expectSame(fail, { setup: (server) => server.on(FAIL, () => json({ success: true, message: '처리했습니다.' })) });
  expect(requests).toEqual([{ url: '/api/orders/12/construction/fail', ...JSON_POST, body: '{"reason":"site_issue","detail":"문이 안 맞음"}' }]);
  expect(steps).toEqual(['알림 처리했습니다.', '새로 고침']);
});

test.each<[string, Reply, string[]]>([
  ['글 없는 성공', () => json({ success: true }), ['알림 시공 불가로 처리했습니다.', '새로 고침']],
  ['성공이라 적힌 500', () => json({ success: true, message: '됨' }, 500), ['알림 됨', '새로 고침']],
  ['error 를 먼저 읽는 400', () => json({ success: false, error: '이미 끝난 주문입니다.', message: '다른 글' }, 400), ['알림 오류: 이미 끝난 주문입니다.']],
  ['권한 없는 403', () => json({ success: false, message: '권한이 없습니다.' }, 403), ['알림 오류: 권한이 없습니다.']],
  ['까닭 없는 409', () => json({ success: false }, 409), ['알림 오류: 시공 불가 처리 실패']],
  ['빈 답', () => json(null), ['알림 오류: 시공 불가 처리 실패']],
  ['JSON 이 아닌 답', () => page(502), ['알림 오류: 서버 응답 형식 오류']],
  ['끊김', () => cut, ['알림 시공 불가 처리 중 오류가 발생했습니다.']],
])('시공 불가의 답에 맞는 글을 띄운다: %s', async (_, reply, expected) => {
  const { steps } = await expectSame(fail, { setup: (server) => server.on(FAIL, reply) });
  expect(steps).toEqual(expected);
});

test('까닭을 받는 창이 없으면 새로 고쳐 달라고 알린다', async () => {
  const { steps } = await expectSame((world) => world.act('constructionFail'), { without: ['FomsReasonSheet'] });
  expect(steps).toEqual(['알림 사유 입력 창을 불러오지 못했습니다. 새로고침한 뒤 다시 시도해 주세요.']);
});

test('이미 접수된 AS 면 창을 열지 않고 알리기만 한다', async () => {
  const { steps } = await expectSame(async (world) => {
    await world.tap('[data-as-open][data-action="openAsAcceptModal"]');
    await world.tap('[data-as-open][data-action="openAsReuploadModal"]');
  });
  const text = '알림 이미 접수된 AS입니다. 처리가 끝났으면 AS 방문 카드에서 [AS 처리 완료]를 눌러 주세요.';
  expect(steps).toEqual([text, text]);
});

test('모르는 이름이거나 주문 번호가 없는 단추는 아무 일도 하지 않는다', async () => {
  const { steps, requests } = await expectSame(async (world) => {
    await world.act('noSuchAction');
    await world.tap('[data-no-order]');
  });
  expect([steps, requests]).toEqual([[], []]);
});

test('완료 준비 단추는 완료 준비 창을 연다', async () => {
  await runNew(async (world) => {
    await world.act('openCompleteGate');
    const sheet = need(world.root, '[data-foms-cgate-sheet]');
    expect([sheet.hidden, sheet.getAttribute('data-order-id')]).toEqual([false, '12']);
  });
});

test('화면에 쓰인 단추 이름이 모두 할 일을 가지고 있다', () => {
  const source = read('frontend/construction_home/work/actions.ts');
  const known = Array.from(source.matchAll(/^ {2}\['(\w+)',/gm), ([, name]) => name);
  const used = ['pc/queue', 'phone/card', 'phone/queue', 'site/detail', 'tablet/work'].flatMap((name) => {
    const html = read(`templates/construction_home/${name}.html`);
    const values = Array.from(html.matchAll(/data-action="([^"]*)"|'data_action': ('\w+')/g), ([, plain, inMap]) => plain ?? inMap ?? '');
    return values.flatMap((value) => (/^\w+$/.test(value) ? [value] : Array.from(value.matchAll(/'(\w+)'/g), ([, each]) => each)));
  });
  expect([...new Set(used)].sort()).toEqual([...known].sort());
});

test('재시공을 취소하면 옛 스크립트가 AS 접수 창을 열고 적어 둔 글을 넣는다', async () => {
  const { steps } = await runNew(async (world) => {
    (Reflect.get(window, 'openAsAcceptModal') as (orderId: string) => void)('12');
    expect(need<HTMLInputElement>(world.root, '#erp-cons-as-order-id').value).toBe('12');
    await world.leave();
    (Reflect.get(window, 'openAsAcceptModal') as (orderId: string) => void)('12');
  });
  expect(steps).toEqual(['열림 erpConstructionAsAcceptModal']);
  expect(read('static/js/construction/foms-remake-cancel.js')).toContain('window.openAsAcceptModal(orderId)');
});
