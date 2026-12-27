import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply, Server } from '../support/server';
import { expectSame, runNew, uploadAll } from './work-screen';
import type { World } from './work-screen';

const ASK = 'GET /api/orders/12/as/finish-ask';
const LIST = 'GET /api/orders/12/attachments';
const REGISTER = 'POST /api/orders/12/as/register';
const BUTTON = '#erp-cons-as-btn';
const MODAL = 'erpConstructionAsAcceptModal';
const LEFT = '시공 완료 처리는 못 했습니다. 주문 상태를 확인해 주세요';

const asks = (needed: boolean): Reply => () => json({ success: true, data: { ask: needed } });
const PHOTOS: Reply = () => json({ success: true, attachments: [
  { id: 1, can_delete: true, is_as_reception: true }, { id: 2, can_delete: true }, { id: 3, can_delete: false, is_as_reception: true },
] });

const ready = (answer: Reply = () => json({ success: true }), needed = false) => (server: Server): void => {
  server.on(ASK, asks(needed));
  server.on(LIST, PHOTOS);
  server.on('DELETE /api/orders/12/attachments/1', () => json({ success: true }));
  server.on(REGISTER, answer);
};

const send = (action: string) => async (world: World): Promise<void> => {
  await world.act(action);
  world.choose('as', '1.jpg', '2.jpg');
  world.fill('#erp-cons-as-content', ' 문이 처짐 ');
  await world.tap(BUTTON);
};
const accept = send('openAsAcceptModal');
const reaccept = send('openAsReuploadModal');
const isLocked = ({ root }: World): boolean => need<HTMLButtonElement>(root, BUTTON).disabled;
const routes = (requests: { method: string; url: string }[]): string[] => requests.map(({ method, url }) => `${method} ${url}`);
const bodyOf = (requests: { body: unknown }[]): unknown => JSON.parse(String(requests[requests.length - 1]?.body));

test('AS 접수는 사진을 올린 뒤 내용과 사진 번호를 보내고 새로 고친다', async () => {
  const { requests, uploads, steps } = await expectSame(accept, { setup: ready() });
  expect(routes(requests)).toEqual([ASK, REGISTER]);
  expect(uploads).toEqual([expect.objectContaining({ category: 'as', files: ['1.jpg', '2.jpg'], folder: 'orders/12/attachments' })]);
  expect(requests[1]?.body).toBe('{"as_content":"문이 처짐","source_screen":"erp_construction_dashboard","reception_attachment_ids":[900,901]}');
  expect(steps).toEqual([`열림 ${MODAL}`, `닫힘 ${MODAL}`, '새로 고침']);
});

test('다시 접수는 접수 사진만 지우고, 지운 뒤에 접수한다', async () => {
  const { requests, shots } = await expectSame(async (world) => {
    await world.act('openAsReuploadModal');
    world.keep();
    await reaccept(world);
  }, { setup: ready() });
  expect(shots[0]).toContain('이번 AS를 접수할 때 올린 사진이 새 사진으로 바뀝니다.');
  expect(routes(requests)).toEqual([ASK, 'GET /api/orders/12/attachments?category=as', 'DELETE /api/orders/12/attachments/1', REGISTER]);
});

test('누구인지 모르는 화면에서는 예전 사진을 건드리지 않는다', async () => {
  const { requests } = await expectSame(reaccept, { setup: ready(), userId: '' });
  expect(routes(requests)).toEqual([ASK, REGISTER]);
});

test('다시 접수로 열었다가 새로 접수로 열면 적던 글과 안내를 치운다', async () => {
  await expectSame(async (world) => {
    await world.act('openAsReuploadModal');
    world.fill('#erp-cons-as-content', '적던 글');
    await world.act('openAsAcceptModal');
    expect(world.status('as')).toBe('');
    expect(need<HTMLInputElement>(world.root, '#erp-cons-as-reupload-mode').value).toBe('0');
    expect(need<HTMLTextAreaElement>(world.root, '#erp-cons-as-content').value).toBe('');
  });
});

test('사진을 고르지 않으면 묻지도 보내지도 않는다', async () => {
  const { requests } = await expectSame(async (world) => {
    await world.tap(BUTTON);
    await world.act('openAsAcceptModal');
    await world.tap(BUTTON);
    expect(world.status('as')).toBe('AS 사진을 선택해주세요.');
  });
  expect(requests).toEqual([]);
});

test('시공이 끝났다고 답하면 시공 완료도 같이 보낸다', async () => {
  const { requests, steps } = await expectSame(async (world) => {
    await accept(world);
    expect(isLocked(world)).toBe(true);
    await world.tap('.foms-as-finish__btn--yes');
  }, { setup: ready(() => json({ success: true, main_flow_closed: true }), true) });
  expect(bodyOf(requests)).toMatchObject({ finish_construction: true });
  expect(steps).toEqual([`열림 ${MODAL}`, `닫힘 ${MODAL}`, '새로 고침']);
});

test('시공 완료를 같이 못 했으면 알린다', async () => {
  const { steps } = await expectSame(async (world) => {
    await accept(world);
    await world.tap('.foms-as-finish__btn--yes');
  }, { setup: ready(() => json({ success: true, main_flow_closed: false }), true) });
  expect(steps[1]).toBe(`알림 AS 접수 완료 · ${LEFT}`);
});

test('아직이라고 답하면 AS 만 접수한다', async () => {
  const { requests } = await expectSame(async (world) => {
    await accept(world);
    await world.tap('.foms-as-finish__btn:not(.foms-as-finish__btn--yes)');
  }, { setup: ready(undefined, true) });
  expect(bodyOf(requests)).not.toHaveProperty('finish_construction');
});

test('묻는 창을 그냥 닫으면 접수를 멈추고 다시 누를 수 있다', async () => {
  const { requests, uploads } = await expectSame(async (world) => {
    await accept(world);
    need<HTMLDialogElement>(world.root, 'dialog').close();
    await world.settle();
    expect(isLocked(world)).toBe(false);
  }, { setup: ready(undefined, true) });
  expect([routes(requests), uploads]).toEqual([[ASK], []]);
});

test('묻는 스크립트가 실리지 않았으면 묻지 않고 접수한다', async () => {
  const { requests } = await expectSame(accept, { setup: ready(), without: ['FomsAsFinishAsk'] });
  expect(routes(requests)).toEqual([REGISTER]);
});

test.each([
  ['못 보냈으면 까닭을 알린다', { sent: false, message: 'AS방에 보내지 못했습니다.' }, ['알림 AS방에 보내지 못했습니다.']], ['보냈으면 알리지 않는다', { sent: true }, []],
])('카카오 채널에 %s', async (_, push, expected) => {
  const { steps } = await expectSame(accept, { setup: ready(() => json({ success: true, channel_push: push })) });
  expect(steps.slice(1, -2)).toEqual(expected);
});

test.each([['openAsAcceptModal', ''], ['openAsReuploadModal', '예전 사진은 그대로 있습니다. ']])('사진이 하나라도 못 올라가면 접수하지 않는다: %s', async (action, kept) => {
  const { requests } = await expectSame(async (world) => {
    await send(action)(world);
    expect(world.status('as')).toBe(`일부 사진을 올리지 못했습니다. ${kept}다시 시도해 주세요.`);
    expect(isLocked(world)).toBe(false);
  }, { setup: ready(), upload: async (options) => ({ ...await uploadAll(options), ok: 1 }) });
  expect(requests.filter(({ method }) => method !== 'GET')).toEqual([]);
});

test('올린 답에 번호가 없는 사진은 빼고 보낸다', async () => {
  const { requests } = await expectSame(accept, { setup: ready(), upload: async () => ({ ok: 2, total: 2, results: [{ success: true, attachment: null }, { success: true, attachment: { id: 7 } }] }) });
  expect(bodyOf(requests)).toMatchObject({ reception_attachment_ids: [7] });
});

test.each<[string, Reply, string]>([
  ['까닭이 있는 400', () => json({ success: false, message: '이미 접수된 AS입니다.' }, 400), '접수 등록 실패: 이미 접수된 AS입니다.'],
  ['권한 없는 403', () => json({ success: false, message: '권한이 없습니다.' }, 403), '접수 등록 실패: 권한이 없습니다.'],
  ['까닭 없는 409', () => json({ success: false, error: '안 읽는 글' }, 409), '접수 등록 실패: 알 수 없음'],
  ['JSON 이 아닌 답', () => page(502), '처리 중 오류가 발생했습니다.'],
  ['끊김', () => cut, '처리 중 오류가 발생했습니다.'],
])('접수하지 못하면 창에 까닭을 적고 단추를 풀어 준다: %s', async (_, reply, text) => {
  const { steps } = await expectSame(async (world) => {
    await accept(world);
    expect(world.status('as')).toBe(text);
    expect(isLocked(world)).toBe(false);
  }, { setup: ready(reply) });
  expect(steps).toEqual([`열림 ${MODAL}`]);
});

test('까닭 글에 태그가 들어 있어도 글자로만 보인다', async () => {
  await runNew(async (world) => {
    await accept(world);
    expect(world.status('as')).toBe('접수 등록 실패: <b>안 됨</b>');
    expect(world.root.querySelector('#erp-cons-as-status b')).toBeNull();
  }, { setup: ready(() => json({ success: false, message: '<b>안 됨</b>' }, 400)) });
});

test('보내는 중에는 다시 눌러도 한 번만 가고, 화면을 떠났다 돌아와도 끝까지 간다', async () => {
  let late = delayed();
  const { requests, steps } = await expectSame(async (world) => {
    late = delayed();
    ready(() => late.reply)(world.server);
    await accept(world);
    await world.tap(BUTTON);
    await world.leave();
    await world.comeBack();
    late.send(json({ success: true }));
    await world.settle();
  });
  expect(routes(requests)).toEqual([ASK, REGISTER]);
  expect(steps).toContain('새로 고침');
});
