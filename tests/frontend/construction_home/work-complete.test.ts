import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply, Server } from '../support/server';
import { expectSame, HOME, runNew, uploadAll } from './work-screen';
import type { World } from './work-screen';

const COMPLETE = 'POST /api/orders/12/construction/complete';
const ITEMS = 'GET /api/orders/12/construction/visit-items';
const BUTTON = '#erp-cons-complete-btn';
const LEAD = '[data-cons-complete-lead]';
const BOX = 'input[data-foms-visit-item]';
const MODAL = 'erpConstructionCompleteModal';

const open = (world: World): Promise<void> => world.act('completeConstruction');
const send = (world: World): Promise<void> => world.tap(BUTTON);
const done = (server: Server): void => { server.on(COMPLETE, () => json({ success: true })); };
const button = ({ root }: World): HTMLButtonElement => need<HTMLButtonElement>(root, BUTTON);

async function openAndSend(world: World): Promise<void> {
  await open(world);
  await send(world);
}

const splitItems = () => json({ success: true, data: { split: true, items: [
  { ref: 'uid-a', name: '붙박이장', last_label: '12/14', precheck: true },
  { ref: 'uid-b', name: '화장대', last_label: '12/20', precheck: false },
] } });

const splitting = (reply: Reply) => ({
  split: true, setup: (server: Server): void => { server.on(ITEMS, splitItems); server.on(COMPLETE, reply); },
});

test('사진 없이 끝내면 코멘트만 보내고 시공 목록으로 간다', async () => {
  const { requests, steps, uploads } = await expectSame(async (world) => {
    await open(world);
    world.keep();
    world.fill('#erp-cons-complete-note', '  깔끔하게 끝남 ');
    await send(world);
  }, { setup: done });
  expect(requests).toEqual([{
    url: '/api/orders/12/construction/complete', method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: '{"completion_note":"깔끔하게 끝남"}',
  }]);
  expect(steps).toEqual([`열림 ${MODAL}`, `닫힘 ${MODAL}`, `이동 ${HOME}`]);
  expect(uploads).toEqual([]);
});

test('창을 열지 않고 완료 단추만 누르면 보내지 않는다', async () => {
  const { requests } = await expectSame(send);
  expect(requests).toEqual([]);
});

test.each([true, false])('고른 사진을 시공 사진으로 먼저 올린다(바로 올리기 %s)', async (direct) => {
  const { uploads, steps, shots } = await expectSame(async (world) => {
    await open(world);
    world.choose('complete', '1.jpg', '2.jpg');
    await send(world);
  }, { setup: done, direct });
  expect(uploads).toEqual([expect.objectContaining({
    orderId: '12', files: ['1.jpg', '2.jpg'], folder: 'orders/12/attachments', category: 'construction', useDirectUpload: direct,
  })]);
  expect(shots[0]).toContain('data-bar="60%"');
  expect(shots[0]).toContain('2개 사진 업로드 완료! 상태 변경 중...');
  expect(steps).toContain(`이동 ${HOME}`);
});

test('사진이 하나라도 못 올라가면 주문을 끝내지 않고 다시 누를 수 있게 한다', async () => {
  const { requests } = await expectSame(async (world) => {
    await open(world);
    world.choose('complete', '1.jpg', '2.jpg');
    await send(world);
    expect(world.status('complete')).toBe('일부 파일 업로드에 실패했습니다. 다시 시도해주세요.');
    expect(button(world).disabled).toBe(false);
  }, { setup: done, upload: async (options) => ({ ...await uploadAll(options), ok: 1 }) });
  expect(requests).toEqual([]);
});

test('사진을 올리는 동안 고친 코멘트가 들어가고, 그 사이 단추는 잠긴다', async () => {
  let release = (): void => undefined;
  const { requests } = await expectSame(async (world) => {
    await open(world);
    world.choose('complete', '1.jpg');
    await send(world);
    expect(button(world).disabled).toBe(true);
    world.keep();
    await send(world);
    world.fill('#erp-cons-complete-note', '올리는 사이에 적음');
    release();
    await world.settle();
  }, { setup: done, upload: async (options) => { await new Promise<void>((resolve) => { release = resolve; }); return uploadAll(options); } });
  expect(requests.map(({ body }) => body)).toEqual(['{"completion_note":"올리는 사이에 적음"}']);
});

test.each<[string, Reply, string]>([
  ['message 를 먼저 읽는 400', () => json({ success: false, message: '시공일이 없습니다.', error: '다른 글' }, 400), '오류: 시공일이 없습니다.'],
  ['권한 없는 403', () => json({ success: false, error: '권한이 없습니다.' }, 403), '오류: 권한이 없습니다.'],
  ['까닭 없는 409', () => json({ success: false }, 409), '오류: 완료 처리에 실패했습니다.'],
  ['태그와 특수 글자', () => json({ success: false, message: '<b>`$5` & "끝"</b>' }, 400), '오류: <b>\\`\\$5\\` & "끝"</b>'],
  ['JSON 이 아닌 답', () => page(502), '처리 중 오류가 발생했습니다.'],
  ['끊김', () => cut, '처리 중 오류가 발생했습니다.'],
])('끝내지 못하면 창에 까닭을 적고 단추를 풀어 준다: %s', async (_, reply, text) => {
  const { steps } = await expectSame(async (world) => {
    await openAndSend(world);
    expect(world.status('complete')).toBe(text);
    expect(button(world).disabled).toBe(false);
  }, { setup: (server) => server.on(COMPLETE, reply) });
  expect(steps).toEqual([`열림 ${MODAL}`]);
});

const LACKING: Reply = () => json({ success: false, message: '증빙이 모자랍니다.', data: { missing: ['after', 'signature', 'note'] } }, 409);

test('증빙이 모자라면 무엇이 모자란지 적고 완료 준비 창을 여는 단추를 둔다', async () => {
  const { shots } = await expectSame(openAndSend, { setup: (server) => server.on(COMPLETE, LACKING) });
  expect(shots[0]).toContain('증빙이 모자랍니다. — 완료 사진 2장, 고객 서명, note이 필요합니다');
  await runNew(async (world) => {
    await openAndSend(world);
    await world.tap('#erp-cons-complete-status [data-action="openCompleteGate"]');
    expect(need(world.root, '[data-foms-cgate-sheet]').hidden).toBe(false);
  }, { setup: (server) => server.on(COMPLETE, LACKING) });
});

test('증빙이 모자란 주문도 관리자가 그대로 끝낼 수 있다', async () => {
  const { overrides, steps } = await expectSame(openAndSend, {
    setup: (server) => server.on(COMPLETE, LACKING), override: () => ({ retried: true, data: { success: true } }),
  });
  expect(overrides).toEqual([expect.objectContaining({ code: 'EVIDENCE_MISSING', body: { completion_note: '' }, message: '증빙이 모자랍니다.' })]);
  expect(steps).toContain(`이동 ${HOME}`);
});

test('관리자가 그만두면 처음 까닭이 남는다', async () => {
  await expectSame(async (world) => {
    await openAndSend(world);
    expect(world.status('complete')).toContain('증빙이 모자랍니다.');
  }, { setup: (server) => server.on(COMPLETE, LACKING), override: () => ({ retried: false }) });
});

test('나눠 시공하는 주문은 고른 제품만 끝내고, 알림을 읽을 시간을 준다', async () => {
  const { requests, steps } = await expectSame(async (world) => {
    await open(world);
    world.keep();
    expect(button(world).textContent).toBe('오늘 시공 끝 — 남은 제품 1개');
    expect(need(world.root, LEAD).textContent).toContain('주문은 지금 단계에 그대로 남아요');
    await send(world);
  }, splitting(() => json({ success: true, data: { mode: 'visit', remaining_summary: '12/20 화장대' } })));
  expect(JSON.parse(String(requests[1]?.body))).toEqual({ completion_note: '', done_item_uids: ['uid-a'], visit_date: '2026-12-14' });
  expect(steps.slice(1)).toEqual([`닫힘 ${MODAL}`, '토스트 오늘 시공 끝 — 남은 시공 12/20 화장대', '기다림 1200', `이동 ${HOME}`]);
});

test('고른 제품이 없으면 단추를 막고, 다 고르면 글을 되돌린다', async () => {
  await expectSame(async (world) => {
    await open(world);
    const [first, second] = world.root.querySelectorAll<HTMLInputElement>(BOX);
    const set = (box: HTMLInputElement | undefined, checked: boolean): void => {
      if (!box) throw new Error('제품 칸이 없습니다.');
      box.checked = checked;
      box.dispatchEvent(new Event('change', { bubbles: true }));
      world.keep();
    };
    set(first, false);
    expect(button(world).disabled).toBe(true);
    set(first, true);
    set(second, true);
    expect(button(world).textContent?.trim()).toBe('완료 처리');
  }, splitting(() => json({ success: true })));
});

test('제품 목록이 바뀌어 거절당하면 목록을 다시 읽는다', async () => {
  const { requests } = await expectSame(openAndSend, splitting(() => json({ success: false, code: 'VISIT_ITEMS_STALE', message: '목록이 바뀌었습니다.' }, 409)));
  expect(requests.map(({ method }) => method)).toEqual(['GET', 'POST', 'GET']);
});

test('제품 목록을 읽는 동안에는 단추를 막고, 늦게 온 목록은 다른 창에 그리지 않는다', async () => {
  let late = delayed();
  await expectSame(async (world) => {
    late = delayed();
    world.server.on(ITEMS, () => late.reply);
    await open(world);
    expect(button(world).disabled).toBe(true);
    world.keep();
    need<HTMLInputElement>(world.root, '#erp-cons-complete-order-id').value = '13';
    late.send(splitItems());
    await world.settle();
    expect(world.root.querySelector(BOX)).toBeNull();
  }, { split: true });
});

test('남은 시공이 있으면 창 위에 적고, 다시 열면 지난 글과 사진을 치운다', async () => {
  const { shots } = await expectSame(async (world) => {
    await open(world);
    world.choose('complete', '1.jpg');
    await send(world);
    await open(world);
    expect(world.status('complete')).toBe('');
    expect(need<HTMLInputElement>(world.root, '#erp-cons-complete-input').files).toHaveLength(0);
  }, { remaining: '남은 시공 12/20 화장대', setup: (server) => server.on(COMPLETE, () => json({ success: false }, 400)) });
  expect(shots[0]).toMatch(/id="erp-cons-complete-remaining">남은 시공 12\/20 화장대</);
});

test('보내는 중에 화면을 떠났다 돌아와도 끝나면 시공 목록으로 간다', async () => {
  let late = delayed();
  const { steps } = await expectSame(async (world) => {
    late = delayed();
    world.server.on(COMPLETE, () => late.reply);
    await openAndSend(world);
    await world.leave();
    await world.comeBack();
    late.send(json({ success: true }));
    await world.settle();
  });
  expect(steps).toContain(`이동 ${HOME}`);
});
