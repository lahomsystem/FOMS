import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply, Server } from '../support/server';
import { expectSame, uploadAll } from './work-screen';
import type { World } from './work-screen';

const LIST = 'GET /api/orders/12/attachments';
const BUTTON = '#erp-cons-reupload-btn';
const MODAL = 'erpConstructionReuploadModal';
const remove = (id: number): string => `DELETE /api/orders/12/attachments/${id}`;

const PHOTOS = () => json({ success: true, attachments: [
  { id: 1, can_delete: true }, { id: 2, can_delete: true, is_signature: true }, { id: 3, can_delete: false }, { id: 4 }, null, { can_delete: true }, { id: 5, can_delete: true },
] });

function ready(server: Server): void {
  server.on(LIST, PHOTOS);
  server.on(remove(1), () => json({ success: true }));
  server.on(remove(5), () => json({ success: true }));
}

async function send(world: World): Promise<void> {
  await world.act('reuploadConstructionPhotos');
  world.choose('reupload', '1.jpg', '2.jpg');
  await world.tap(BUTTON);
}

const isLocked = ({ root }: World): boolean => need<HTMLButtonElement>(root, BUTTON).disabled;

test('새 사진을 다 올린 뒤에 지울 수 있는 예전 사진만 지우고, 서명은 남긴다', async () => {
  const { requests, uploads, steps, shots } = await expectSame(send, { setup: ready });
  expect(requests.map(({ method, url }) => `${method} ${url}`)).toEqual(['GET /api/orders/12/attachments?category=construction', remove(1), remove(5)]);
  expect(uploads).toEqual([expect.objectContaining({ category: 'construction', files: ['1.jpg', '2.jpg'] })]);
  expect(steps).toEqual([`열림 ${MODAL}`, `닫힘 ${MODAL}`, '새로 고침']);
  expect(shots[0]).toContain('새 사진 2장을 올렸습니다.');
});

test('고른 장수를 적고, 다시 열면 지운다', async () => {
  await expectSame(async (world) => {
    const count = (): string | null => need(world.root, '#erp-cons-reupload-count').textContent;
    await world.act('reuploadConstructionPhotos');
    world.keep();
    world.choose('reupload', '1.jpg', '2.jpg', '3.jpg');
    expect(count()).toBe('3장을 골랐습니다.');
    await world.act('reuploadConstructionPhotos');
    expect(count()).toBe('여러 장을 한 번에 고를 수 있습니다.');
  });
});

test('사진을 고르지 않으면 보내지 않는다', async () => {
  const { requests, uploads } = await expectSame(async (world) => {
    await world.tap(BUTTON);
    expect(world.status('reupload')).toBe('');
    await world.act('reuploadConstructionPhotos');
    await world.tap(BUTTON);
    expect(world.status('reupload')).toBe('새 사진을 선택해주세요.');
  });
  expect([requests, uploads]).toEqual([[], []]);
});

test('새 사진이 하나라도 못 올라가면 예전 사진을 지우지 않는다', async () => {
  const { requests, steps } = await expectSame(async (world) => {
    await send(world);
    expect(world.status('reupload')).toBe('일부 사진을 올리지 못했습니다. 예전 사진은 그대로 있습니다. 다시 시도해 주세요.');
    expect(isLocked(world)).toBe(false);
  }, { setup: ready, upload: async (options) => ({ ...await uploadAll(options), ok: 1 }) });
  expect(requests).toHaveLength(1);
  expect(steps).toEqual([`열림 ${MODAL}`]);
});

test('지우지 못한 예전 사진은 몇 장인지 알리고 마저 끝낸다', async () => {
  const { steps } = await expectSame(send, { setup: (server) => {
    server.on(LIST, PHOTOS);
    server.on(remove(1), () => json({ success: false }, 403));
    server.on(remove(5), () => cut);
  } });
  expect(steps.slice(1)).toEqual(['알림 새 사진은 올라갔지만 예전 사진 2장을 지우지 못했습니다. 첨부에서 직접 지워 주세요.', `닫힘 ${MODAL}`, '새로 고침']);
});

test.each<[string, Reply]>([
  ['거절', () => json({ success: false, message: '권한이 없습니다.' }, 403)], ['JSON 이 아닌 답', () => page(502)], ['끊김', () => cut],
])('예전 사진 목록을 못 읽으면(%s) 새 사진도 올리지 않는다', async (_, reply) => {
  const { uploads } = await expectSame(async (world) => {
    await send(world);
    expect(world.status('reupload')).toBe('처리 중 오류가 발생했습니다.');
    expect(isLocked(world)).toBe(false);
  }, { setup: (server) => server.on(LIST, reply) });
  expect(uploads).toEqual([]);
});

test('올리는 스크립트가 없거나 던지면 창에 적고 단추를 풀어 준다', async () => {
  const act = async (world: World): Promise<void> => {
    await send(world);
    expect(world.status('reupload')).toBe('처리 중 오류가 발생했습니다.');
    expect(isLocked(world)).toBe(false);
  };
  await expectSame(act, { setup: ready, without: ['fomsUploadOrderAttachmentsBatch'] });
  await expectSame(act, { setup: ready, upload: () => Promise.reject(new Error('끊김')) });
});

test('보내는 중에는 다시 눌러도 한 번만 가고, 화면을 떠났다 돌아와도 끝까지 간다', async () => {
  let late = delayed();
  const { uploads, steps } = await expectSame(async (world) => {
    late = delayed();
    ready(world.server);
    world.server.on(LIST, () => late.reply);
    await send(world);
    expect(isLocked(world)).toBe(true);
    await world.tap(BUTTON);
    await world.leave();
    await world.comeBack();
    late.send(PHOTOS());
    await world.settle();
  });
  expect(uploads).toHaveLength(1);
  expect(steps).toContain('새로 고침');
});
