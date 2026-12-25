import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply, Server } from '../support/server';
import { buttonOf, COMPLETE, DONE_BUTTON, errorOf, expectSame, good, READY, saved, STRUCTURED, VISIT } from './gate-support';

const ready = (server: Server): void => {
  server.on(STRUCTURED, () => saved(READY));
  server.on('GET /api/orders/77/attachments', () => json({ success: true, attachments: [] }));
};
const SPLIT = '<div data-visit-date="2026-12-16" data-order-id="77"></div>';
const splitReady = (server: Server): void => {
  ready(server);
  server.on(VISIT, () => good({ split: true, items: [{ ref: 'a', name: '붙박이장', precheck: true }, { ref: 'b', name: '신발장', precheck: false }] }));
};

test('메모를 다듬어 보내고, 끝나면 창을 닫고 새로 읽는다', async () => {
  const { requests, reloads, keys } = await expectSame(async (world) => {
    world.server.on(COMPLETE, () => good());
    await world.open();
    need<HTMLTextAreaElement>(world.sheet, '[data-foms-cgate-note]').value = '  문 앞에 두었음 \n';
    await world.tap(DONE_BUTTON);
    expect(world.sheet.hidden).toBe(true);
    await world.wait(0);
  }, { setup: ready });
  expect(requests[requests.length - 1]).toEqual({ url: '/api/orders/77/construction/complete', method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: '{"completion_note":"문 앞에 두었음"}' });
  expect(reloads).toBe(1);
  expect(keys).toHaveLength(1);
});

test('제품 일부만 끝낸 날은 고른 제품을 함께 보내고, 알림을 읽을 틈을 둔다', async () => {
  const { requests, signals, shots } = await expectSame(async (world) => {
    world.server.on(COMPLETE, () => good({ mode: 'visit', remaining_summary: '신발장' }));
    await world.open();
    await world.tap(DONE_BUTTON);
    for (const ms of [0, 1199, 1]) {
      await world.wait(ms);
      world.keep();
    }
  }, { rows: SPLIT, setup: splitReady });
  expect(JSON.parse((requests[requests.length - 1] as { body: string }).body)).toEqual({ completion_note: '', done_item_uids: ['a'], visit_date: '2026-12-16' });
  expect(signals).toContainEqual(['알림', '오늘 시공 끝 — 남은 시공 신발장']);
  expect(shots.map(({ reloads }) => reloads)).toEqual([0, 0, 1, 1]);
});

test.each<[string, Reply]>([
  ['400', () => json({ success: false, error: '시공 후 사진이 모자랍니다.' }, 400)],
  ['403', () => json({ success: false, message: '권한이 없습니다.' }, 403)],
  ['409', () => json({ success: false, error: '이미 완료한 주문입니다.', code: 'ALREADY' }, 409)],
  ['428', () => json({ success: false, error: '새로 고침이 필요합니다.' }, 428)],
  ['200 인데 성공이 아님', () => json({ success: false, error: '아직 끝낼 수 없습니다.' })],
  ['까닭 없는 500', () => json({ success: false }, 500)],
  ['오류 화면', () => page(502)],
  ['로그인 화면', () => page(200)],
  ['끊김', () => cut],
])('거절되면 까닭을 보이고 다시 누를 수 있다: %s', async (_, reply) => {
  for (const withoutWrite of [false, true]) {
    const { reloads, keys } = await expectSame(async (world) => {
      world.server.on(COMPLETE, reply);
      await world.open();
      await world.tap(DONE_BUTTON);
      expect(errorOf(world)).not.toBe('');
      expect([world.sheet.hidden, buttonOf(world).disabled, buttonOf(world).hasAttribute('data-busy')]).toEqual([false, false, false]);
      world.keep();
      world.server.on(COMPLETE, () => good());
      await world.tap(DONE_BUTTON);
      await world.wait(0);
    }, { setup: ready, withoutWrite });
    expect(reloads).toBe(1);
    expect(new Set(keys).size).toBe(2);
  }
});

test('그사이 제품이 바뀌었으면 까닭을 남긴 채 목록을 다시 읽는다', async () => {
  await expectSame(async (world) => {
    world.server.on(COMPLETE, () => json({ success: false, error: '제품이 바뀌었습니다.', code: 'VISIT_ITEMS_STALE' }, 409));
    await world.open();
    world.server.on(VISIT, () => good({ split: true, items: [{ ref: 'c', name: '책장', precheck: true }] }));
    await world.tap(DONE_BUTTON);
    expect(world.server.sentTo(VISIT)).toHaveLength(2);
    expect(errorOf(world)).toBe('제품이 바뀌었습니다.');
    expect(world.sheet.querySelectorAll('[data-foms-visit-item]')).toHaveLength(1);
  }, { rows: SPLIT, setup: splitReady });
});

test('보내는 동안에는 단추가 꺼져 있어 또 눌러도 한 번만 간다', async () => {
  const late = [delayed(), delayed()];
  let turn = 0;
  const { reloads } = await expectSame(async (world) => {
    const answer = late[turn++];
    if (!answer) throw new Error('답이 모자랍니다.');
    world.server.on(COMPLETE, () => answer.reply);
    await world.open();
    await world.tap(DONE_BUTTON);
    await world.tap(DONE_BUTTON);
    expect(buttonOf(world).getAttribute('data-busy')).toBe('1');
    await world.tap('[data-foms-cgate-sign-clear]');
    expect(buttonOf(world).disabled).toBe(true);
    world.keep();
    answer.send(good());
    await world.wait(0);
    await world.wait(0);
    expect(world.server.sentTo(COMPLETE)).toHaveLength(1);
  }, { setup: ready });
  expect(reloads).toBe(1);
});

test.each([['성공', good()], ['거절', json({ success: false, error: '이미 완료한 주문입니다.' }, 409)]])('보내는 중 떠났다가 돌아와도 새 창에서 다시 열고 닫을 수 있다: %s', async (_, reply) => {
  const late = [delayed(), delayed()];
  let turn = 0;
  await expectSame(async (world) => {
    const answer = late[turn++];
    if (!answer) throw new Error('답이 모자랍니다.');
    world.server.on(COMPLETE, () => answer.reply);
    await world.open();
    await world.tap(DONE_BUTTON);
    await world.comeBack();
    answer.send(reply);
    await world.wait(0);
    expect(errorOf(world)).toBe('');
    await world.open();
    expect(buttonOf(world).disabled).toBe(false);
    world.keep();
    await world.fire(document, 'keydown', { key: 'Escape' });
    expect(world.sheet.hidden).toBe(true);
  }, { setup: ready });
});
