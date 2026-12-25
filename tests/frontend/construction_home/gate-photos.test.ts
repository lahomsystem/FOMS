import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply, Server } from '../support/server';
import { errorOf, EVIDENCE, expectSame, good, STRUCTURED } from './gate-support';
import type { Batch, World } from './gate-support';

const photos = (count: number): File[] => Array.from({ length: count }, (_, i) => new File(['사진'], `after_${i + 1}.jpg`, { type: 'image/jpeg' }));
const names = (world: World, kind = 'after'): number => need(world.sheet, `[data-foms-cgate-thumbs="${kind}"]`).children.length;

/** 사진을 고른다. 고른 칸은 곧바로 비워져야 한다. */
async function pick(world: World, files: File[], kind = 'after'): Promise<void> {
  const input = need<HTMLInputElement>(world.sheet, `[data-foms-cgate-input="${kind}"]`);
  let value = 'C:\\fakepath\\after_1.jpg';
  Object.defineProperty(input, 'files', { configurable: true, value: files });
  Object.defineProperty(input, 'value', { configurable: true, get: () => value, set: (next: string) => { value = next; } });
  await world.fire(input, 'change');
  expect(value).toBe('');
}

function batchOf(world: World, index = 0): Batch {
  const batch = world.batches[index];
  if (!batch) throw new Error('공용 올리기를 부르지 않았습니다.');
  return batch;
}

const tell = (batch: Batch, index: number, result: unknown): void => {
  batch.options.onFileDone({ entry: { originalFile: batch.options.files[index] }, result });
};
const uploaded = (id: number) => ({ success: true, attachment: { id } });

/** 증빙에 넣은 차례대로 쌓아 돌려주는 서버. 한꺼번에 몇 개가 들어왔는지도 센다. */
function countingEvidence(server: Server): { most: number } {
  const seen = { most: 0 };
  const after: unknown[] = [];
  let now = 0;
  server.on(EVIDENCE, async ({ body }) => {
    now += 1;
    seen.most = Math.max(seen.most, now);
    await Promise.resolve();
    now -= 1;
    after.push((body as { attachment_id: unknown }).attachment_id);
    return good({ after: [...after] });
  });
  return seen;
}

test('여섯 장을 한꺼번에 골라도 모두 올라가고, 증빙에는 한 장씩 차례로 들어간다', async () => {
  const { batches, requests, signals } = await expectSame(async (world) => {
    const counted = countingEvidence(world.server);
    await world.open();
    const files = photos(6);
    await pick(world, files);
    expect(names(world)).toBe(6);
    world.keep();
    files.forEach((_, i) => tell(batchOf(world), i, uploaded(500 + i)));
    batchOf(world).finish();
    await world.wait(0);
    expect(counted.most).toBe(1);
    expect(world.server.sentTo(EVIDENCE).map(({ body }) => body)).toEqual(files.map((_, i) => ({ kind: 'after', attachment_id: 500 + i })));
    expect([names(world), errorOf(world)]).toEqual([6, '']);
    expect(need(world.sheet, '[data-foms-cgate-count="after"]').textContent).toBe('6장');
  });
  expect(batches).toEqual([{ orderId: '77', files: photos(6).map((file) => file.name), folder: 'orders/77/construction', category: 'construction', quality: 0.8, useDirectUpload: false }]);
  expect(requests).toHaveLength(7);
  expect(signals).toHaveLength(7);
});

test('네 장 가운데 한 장만 실패하면 그 미리보기만 빠지고 나머지는 들어간다', async () => {
  await expectSame(async (world) => {
    countingEvidence(world.server);
    await world.open();
    await pick(world, photos(4));
    [0, 1, 2, 3].forEach((i) => tell(batchOf(world), i, i === 1 ? { success: false, message: '사진 한 장을 못 올렸습니다.' } : uploaded(500 + i)));
    batchOf(world).finish();
    await world.wait(0);
    expect([names(world), errorOf(world)]).toEqual([3, '사진 한 장을 못 올렸습니다.']);
    expect(world.server.sentTo(EVIDENCE)).toHaveLength(3);
  });
});

const FAILED = '사진 업로드에 실패했습니다. 다시 시도하세요.';
test.each<[string, unknown, string]>([
  ['까닭이 error 에 있음', { success: false, error: '용량이 큽니다.' }, '용량이 큽니다.'],
  ['까닭이 없음', { success: false }, FAILED],
  ['답이 없음', null, FAILED],
  ['첨부 번호가 없음', { success: true, attachment: {} }, FAILED],
  ['성공이 아닌데 첨부가 있음', { success: false, attachment: { id: 3 } }, FAILED],
])('한 장이 올라가지 않은 까닭을 보인다: %s', async (_, result, text) => {
  const { requests } = await expectSame(async (world) => {
    await world.open();
    await pick(world, photos(1), 'before');
    tell(batchOf(world), 0, result);
    await world.wait(0);
    expect([names(world, 'before'), errorOf(world)]).toEqual([0, text]);
  });
  expect(requests).toHaveLength(1);
});

test.each<[string, Reply]>([
  ['400', () => json({ success: false, error: '첨부가 이 주문 것이 아닙니다.' }, 400)],
  ['403', () => json({ success: false, message: '권한이 없습니다.' }, 403)],
  ['409', () => json({ success: false, error: '그사이 바뀌었습니다.' }, 409)],
  ['까닭 없는 500', () => json({ success: false }, 500)],
  ['오류 화면', () => page(502)],
  ['끊김', () => cut],
])('증빙에 넣지 못하면 그 사진을 뺀다: %s', async (_, reply) => {
  for (const withoutWrite of [false, true]) {
    await expectSame(async (world) => {
      world.server.on(EVIDENCE, reply);
      await world.open();
      await pick(world, photos(2));
      tell(batchOf(world), 0, uploaded(1));
      await world.wait(0);
      expect(names(world)).toBe(1);
      expect(errorOf(world)).not.toBe('');
    }, { withoutWrite });
  }
});

test('올리기가 통째로 멈추면 답이 없던 사진만 뺀다', async () => {
  await expectSame(async (world) => {
    countingEvidence(world.server);
    await world.open();
    await pick(world, photos(3));
    tell(batchOf(world), 0, uploaded(1));
    batchOf(world).break(new Error('멈춤'));
    await world.wait(0);
    expect([names(world), errorOf(world)]).toEqual([1, FAILED]);
  });
});

test('고르지 않은 사진의 답은 흘려버린다', async () => {
  const { requests } = await expectSame(async (world) => {
    await world.open();
    await pick(world, photos(1));
    batchOf(world).options.onFileDone({ entry: null, result: uploaded(1) });
    batchOf(world).options.onFileDone({ entry: { originalFile: photos(1)[0] }, result: uploaded(1) });
    await world.wait(0);
  });
  expect(requests).toHaveLength(1);
});

test('공용 올리기가 아직 없으면 새로 고쳐 달라고 한다', async () => {
  await expectSame(async (world) => {
    await world.open();
    await pick(world, photos(1));
    expect([names(world), errorOf(world)]).toEqual([0, '사진을 올릴 준비가 안 됐습니다. 화면을 새로 고친 뒤 다시 올려 주세요.']);
  }, { withoutUpload: true });
});

test('아무것도 고르지 않았거나 주문 번호가 없으면 올리지 않는다', async () => {
  const { batches } = await expectSame(async (world) => {
    await pick(world, photos(1));
    await world.open();
    await pick(world, []);
    await world.fire(need(world.sheet, '[data-foms-cgate-note]'), 'change');
  });
  expect(batches).toEqual([]);
});

test('바로 올리기 설정과 동영상 표시를 그대로 넘긴다', async () => {
  const { batches } = await expectSame(async (world) => {
    await world.open();
    await pick(world, [new File(['영상'], '현장.MOV'), new File(['영상'], '이름만', { type: 'video/mp4' }), ...photos(1)]);
  }, { rows: '<div id="foms-construction-config" data-foms-direct-upload="true"></div>' });
  expect(batches).toMatchObject([{ useDirectUpload: true }]);
});

test('두 번 나눠 고르면 두 묶음이 따로 올라간다', async () => {
  const { batches } = await expectSame(async (world) => {
    countingEvidence(world.server);
    await world.open();
    await pick(world, photos(1));
    await pick(world, photos(2), 'before');
    tell(batchOf(world, 1), 1, uploaded(8));
    tell(batchOf(world, 0), 0, uploaded(7));
    await world.wait(0);
    expect(world.server.sentTo(EVIDENCE)).toHaveLength(2);
  });
  expect(batches).toHaveLength(2);
});

test('올리는 중 떠났다가 돌아와도 새 창은 그대로이고, 늦은 답이 새 창을 고치지 않는다', async () => {
  const late = [delayed(), delayed()];
  let turn = 0;
  await expectSame(async (world) => {
    const answer = late[turn++];
    if (!answer) throw new Error('답이 모자랍니다.');
    world.server.on(EVIDENCE, () => answer.reply);
    await world.open();
    await pick(world, photos(1));
    tell(batchOf(world), 0, uploaded(1));
    await world.comeBack();
    world.server.on(STRUCTURED, () => json({ success: true, structured_data: null }));
    await world.open();
    answer.send(good({ after: [1] }));
    await world.wait(0);
    expect(need(world.sheet, '[data-foms-cgate-count="after"]').textContent).toBe('0장 · 2장 더');
  });
});
