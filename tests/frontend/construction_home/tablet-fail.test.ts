import { expect, test } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { activeHome, expectSame, FAIL } from './tablet-support';
import type { World } from './tablet-support';

const BUTTON = '[data-cwork-panel="12"] [data-cwork-fail]';
const SUBMIT = '[data-foms-reason-submit]';
const good: Reply = () => json({ success: true, message: '시공 불가로 처리되었습니다.' });

async function fail(world: World, reason = 'drawing_error', detail = ''): Promise<void> {
  await world.tap(`${BUTTON} span`);
  await world.tap(`[data-foms-reason-option="${reason}"]`);
  need<HTMLTextAreaElement>(world.root, '[data-foms-reason-detail]').value = detail;
  await world.tap(SUBMIT);
}

test('시공 불가를 누르면 까닭 넷을 고르는 창이 열린다', async () => {
  const { requests, prevented } = await expectSame(async (world) => {
    await world.tap(BUTTON);
    const sheet = need(world.root, '[data-foms-reason-sheet]');
    expect(sheet.hidden).toBe(false);
    expect(textOf(sheet, '[data-foms-reason-title]')).toBe('시공 불가 처리');
    expect(textOf(sheet, SUBMIT)).toBe('시공 불가');
    expect(textOf(sheet, '[data-foms-reason-detail-label]')).toBe('상세 사유 (선택)');
    expect(Array.from(sheet.querySelectorAll('.foms-reason-sheet__option'), (each) => (each.textContent ?? '').trim())).toEqual(['도면 오류', '실측 오류', '제품 불량', '현장 문제']);
    expect(activeHome(world)).toBe('12');
    world.keep();
    await world.tap('.foms-reason-sheet__cancel');
  });
  expect(requests).toEqual([]);
  expect(prevented[0]).toBe(true);
});

test.each(['drawing_error', 'measurement_error', 'product_defect', 'site_issue'])('고른 까닭(%s)과 적은 글을 보내고 화면을 새로 읽는다', async (reason) => {
  const { requests, reloads, alerts } = await expectSame((world) => fail(world, reason, ' 문이 안 맞음 '), { setup: (server) => server.on(FAIL, good) });
  expect(requests).toEqual([{
    url: '/api/orders/12/construction/fail', method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' }, body: `{"reason":"${reason}","detail":"문이 안 맞음"}`,
  }]);
  expect([reloads, alerts]).toEqual([1, []]);
});

test.each<[string, Reply, string]>([
  ['까닭이 error 에 있는 400', () => json({ success: false, error: '이미 끝난 주문입니다.', message: '다른 글' }, 400), '이미 끝난 주문입니다.'],
  ['까닭이 message 에 있는 409', () => json({ success: false, message: '재시공 중입니다.' }, 409), '재시공 중입니다.'],
  ['권한 없는 403', () => json({ success: false, message: '권한이 없습니다.' }, 403), '권한이 없습니다.'],
  ['까닭 없는 400', () => json({ success: false }, 400), '시공 불가 처리 실패'],
  ['200 인데 success 칸이 없음', () => json({}), '시공 불가 처리 실패'],
  ['까닭이 묶음으로 온 500', () => json({ success: false, error: { code: 'INTERNAL_ERROR', message: '서버 오류' } }, 500), '[object Object]'],
  ['JSON 이 아닌 답', () => page(502), '서버 응답 형식 오류'],
  ['로그인 화면으로 온 200', () => page(200), '서버 응답 형식 오류'],
  ['끊김', () => cut, '시공 불가 처리 중 오류가 발생했습니다.'],
])('보내지 못하면 까닭을 알리고 화면을 새로 읽지 않는다: %s', async (_, reply, text) => {
  const { alerts, reloads } = await expectSame((world) => fail(world), { setup: (server) => server.on(FAIL, reply) });
  expect(alerts).toEqual([text]);
  expect(reloads).toBe(0);
});

test('거절당한 뒤 다시 보낼 수 있고, 까닭 창의 확인을 두 번 눌러도 한 번만 보낸다', async () => {
  const { requests, reloads } = await expectSame(async (world) => {
    world.server.on(FAIL, () => json({ success: false, message: '잠시 뒤에' }, 409));
    await fail(world);
    world.server.on(FAIL, good);
    await fail(world, 'site_issue');
    await world.tap(SUBMIT);
  });
  expect(requests).toHaveLength(2);
  expect(reloads).toBe(1);
});

test('답을 기다리는 동안 창을 다시 열어 보내면 옛 화면처럼 또 보낸다', async () => {
  const { requests, reloads } = await expectSame(async (world) => {
    const waits = [delayed(), delayed()];
    let sent = 0;
    world.server.on(FAIL, () => waits[sent++]?.reply ?? json({}));
    await fail(world);
    await fail(world);
    for (const wait of waits) wait.send(json({ success: true }));
    await world.signal();
  });
  expect(requests).toHaveLength(2);
  expect(reloads).toBe(2);
});

test.each<[string, Reply, number, string[]]>([
  ['성공', good, 1, []],
  ['거절', () => json({ success: false, message: '재시공 중입니다.' }, 409), 0, ['재시공 중입니다.']],
])('보내는 중에 나갔다 돌아와도 결과를 알린다: %s', async (_, reply, reloads, alerts) => {
  const seen = await expectSame(async (world) => {
    const wait = delayed();
    world.server.on(FAIL, () => wait.reply);
    await fail(world);
    await world.leave();
    await world.comeBack();
    wait.send(await reply({ method: 'POST', path: '', query: {}, body: null }));
    await world.signal();
  });
  expect([seen.reloads, seen.alerts]).toEqual([reloads, alerts]);
});

test('까닭 창 스크립트가 없으면 새로 고침하라고 알린다', async () => {
  const { alerts, requests } = await expectSame(async (world) => { await world.tap(BUTTON); }, { withoutReason: true });
  expect(alerts).toEqual(['사유 입력 창을 불러오지 못했습니다. 새로고침한 뒤 다시 시도해 주세요.']);
  expect(requests).toEqual([]);
});

test('주문 번호가 빈 단추는 창을 열지 않고, 시공 완료 단추는 건드리지 않는다', async () => {
  const { prevented } = await expectSame(async (world) => {
    need(world.root, BUTTON).setAttribute('data-order-id', '');
    await world.tap(BUTTON);
    expect(need(world.root, '[data-foms-reason-sheet]').hidden).toBe(true);
    // 완료 준비 창은 처리 단추를 맡은 다른 모듈이 연다. 여기서는 태블릿 코드만 보려고 그 이름을 뗀다.
    const complete = need(world.root, '[data-cwork-panel="12"] .erp-construction-action');
    complete.removeAttribute('data-action');
    await world.tap('[data-cwork-panel="12"] .erp-construction-action');
  });
  expect(prevented).toEqual([true, false]);
});
