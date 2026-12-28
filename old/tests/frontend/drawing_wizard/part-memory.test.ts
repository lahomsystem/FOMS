/** 그림 종류 기억이 옛 스크립트와 같은 때에 같은 글을 서버로 보내는지 본다. */

import { expect, test, vi } from 'vitest';
import type { PartGuess } from '../../../frontend/drawing_wizard/part/ai';
import type { MemorySetup } from '../../../frontend/drawing_wizard/part/memory';
import type { ImageObject, Part, PartLabel, Sheet } from '../../../frontend/drawing_wizard/core/types';
import { calm } from '../drawing_detail/document';
import { anyPart, dice, fakeCanvas, LABELS, loadedPicture, picture, sameParts, sheetOf, type Kit } from './part-kit';
import { outside } from './part-outside';

type Memory = Kit['memory'];

/** 서버가 하는 답. 부른 차례대로 하나씩 꺼내고, 떨어지면 빈 답을 한다. */
type Reply = object | 'fail' | 'never';

interface Desk { memory: Memory; ai: Kit['ai']; sent: unknown[]; sheets: Sheet[]; replies: Reply[]; wait(ms: number): Promise<void> }

const guess = (more: Partial<PartGuess> = {}): PartGuess => ({ label: '정면·내부', ai: '정면·내부', conf: 0.8, head: 'h1', fam: 'front', famConf: 0.9,
  feat: Float32Array.from([0.5, -0.25, 1, 0]), fv: 'f1', ...more });
const named = (id: string, label: PartLabel, more: Partial<Part> = {}, rest: Partial<ImageObject> = {}): ImageObject => (
  picture(id, { part: { label, src: 'ai', ...more }, ...rest }));
const ALL_ON = { store: true, follow: true, spread: true };

/** 기억을 켠 화면에서 장면을 돌린다. 서버로 나간 글은 글자 그대로 남긴다. */
function atDesk<T>(scene: (desk: Desk) => Promise<T>, policy: MemorySetup['policy'] = ALL_ON): Promise<{ sent: unknown[]; result: T }> {
  return sameParts(async ({ memory, ai }) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const sent: unknown[] = [], sheets: Sheet[] = [], replies: Reply[] = [];
    memory.init({
      base: '/api/orders/7', orderId: 7, policy, sheets: () => sheets,
      fetch: (url, options) => {
        sent.push([url, options.method, options.headers, options.body]);
        const reply = replies.shift() ?? {};
        if (reply === 'fail') return Promise.reject(new Error('끊김'));
        if (reply === 'never') return new Promise(() => undefined);
        return Promise.resolve({ status: 200, data: { success: true, data: {} }, ...reply });
      },
      imageFor: (key) => (key.includes('gone') ? null : loadedPicture(4, 4)),
    });
    const wait = async (ms: number): Promise<void> => { await vi.advanceTimersByTimeAsync(ms); await calm(); };
    const result = await scene({ memory, ai, sent, sheets, replies, wait });
    await calm();
    return { sent, result };
  });
}
const answer = (data: object): Reply => ({ data: { success: true, data } });

test('특징은 절반 길이로 줄여 보낸다', async () => {
  const [short] = await sameParts(({ memory }) => {
    const roll = dice(31), edges = [0, -0, 1, -1, 65504, 65520, 1e6, 6e-8, 5e-8, 1e-9, -3e-5, 6.1e-5, NaN, Infinity, -Infinity];
    return [memory.f16b64(Float32Array.from([1, -1])), memory.f16b64(Float32Array.from(edges)),
      memory.f16b64(Float32Array.from({ length: 5000 }, () => (roll.next() - 0.5) * 2 ** -roll.upTo(26)))];
  });
  expect(short).toBe('ADwAvA==');
});

test('판 이름 · 닮은 정도 · 주방 짝 · 이름표 모으기', async () => {
  await sameParts(({ memory }) => {
    const roll = dice(32);
    memory.noteSim('a', 0.9);
    memory.noteSim('b', undefined);
    return [
      ['h1', 'h1.m', '', undefined, 'abcdefghijklmnopqrst'].map(memory.memHead), ['a', 'b'].map(memory.simOf),
      Array.from({ length: 300 }, () => {
        const objects = Array.from({ length: 1 + roll.upTo(5) }, (_, n) => (
          picture(`p${n}`, { part: anyPart(roll), key: roll.pick(['k1', 'k2', 'k3', '']) })));
        const sheet = sheetOf(...objects);
        return [memory.partnerOf(sheet, objects[0]!, roll.pick(LABELS)), memory.isMem(objects[0]!.part), memory.labelMap([sheet, sheetOf(objects[0]!)])];
      }),
      memory.partnerOf(null, picture('a'), '정면·내부'), memory.isMem(undefined),
    ];
  });
});

test('알아본 그림은 0.8초 모았다가 한 번에 남긴다', async () => {
  const { sent } = await atDesk(async ({ memory, wait, sent }) => {
    memory.remember(named('a', '정면·도어', { src: 'user' }), guess({ head: 'h1.m' }));
    memory.remember(picture('b'), guess({ label: '미분류', conf: undefined, ai: undefined, head: undefined }));
    memory.remember(picture('c', { key: 'orders/8/drawing_wizard/assets/c.png' }), guess());
    memory.remember(null, guess());
    memory.remember(picture('d'), null);
    await wait(799);
    expect(sent).toHaveLength(0);
    await wait(1);
  });
  expect(sent).toEqual([[expect.stringMatching(/part-memory$/), 'POST', { 'Content-Type': 'application/json' }, expect.stringContaining('"src":"user"')]]);
});

test('알아보며 남긴 이름표는 그대로면 다시 보내지 않는다', async () => {
  const { sent } = await atDesk(async ({ memory, sheets, wait }) => {
    const seen = named('a', '사진');
    sheets.push(sheetOf(seen));
    memory.remember(seen, guess());
    memory.labelsChanged();
    await wait(800);
    await wait(1500);
  });
  expect(sent).toHaveLength(1);
});

test('서른 장이 모이면 기다리지 않고 보낸다', async () => {
  const { sent } = await atDesk(async ({ memory, wait }) => {
    for (let n = 0; n < 65; n += 1) memory.remember(picture(`p${n}`), guess());
    await wait(0);
    await wait(800);
  });
  expect(sent).toHaveLength(3);
});

test('이름표는 바뀐 것만 보내고, 보내지 못했으면 다음에 다시 보낸다', async () => {
  const { sent } = await atDesk(async ({ memory, sheets, replies, wait }) => {
    sheets.push(sheetOf(named('a', '사진'), named('b', '평면·상판', { src: 'user' }), named('c', '사진', {}, { key: '남의 그림' })));
    replies.push('fail', { status: 500 }, { data: { success: false } });
    for (let round = 0; round < 5; round += 1) { memory.labelsChanged(); memory.labelsChanged(); await wait(1499); await wait(1); }
    sheets.push(sheetOf(named('a', '서랍 단면', { src: 'user' })));
    memory.labelsChanged();
    await wait(1500);
  });
  expect(sent).toHaveLength(5);
});

test('서버에 특징이 없는 그림은 받아 둔 모델이 있을 때만 다시 뽑는다', async () => {
  for (const has of [true, false]) {
    const { sent } = await atDesk(async ({ memory, replies, wait }) => {
      fakeCanvas();
      outside([], { shelf: has ? 'full' : 'empty' });
      const missing = ['a', 'a', 'gone'].map((id) => picture(id).key).concat('남의 그림');
      replies.push(answer({ missing }), answer({ missing }), answer({ missing: [] }));
      memory.remember(picture('a'), guess());
      await wait(800);
      memory.remember(picture('b'), guess());
      for (let step = 0; step < 6; step += 1) await wait(800);
    });
    const features = sent.flatMap((one) => (JSON.parse((one as string[])[3]!) as { items: object[] }).items).filter((item) => !('label' in item));
    expect(features).toHaveLength(has ? 1 : 0);
  }
});

test('다시 뽑는 것은 마흔 장까지다', async () => {
  const { sent } = await atDesk(async ({ memory, replies, wait }) => {
    fakeCanvas();
    outside([], { shelf: 'full' });
    replies.push(answer({ missing: Array.from({ length: 45 }, (_, n) => picture(`p${n}`).key) }));
    memory.remember(picture('a'), guess());
    for (let step = 0; step < 30; step += 1) await wait(800);
  });
  expect(sent.flatMap((one) => (JSON.parse((one as string[])[3]!) as { items: object[] }).items)).toHaveLength(41);
});

test('새 그림은 비슷한 그림의 종류를 따르고, 1.5초 안에 답이 없으면 그만둔다', async () => {
  const verdict = { label: '사진', sim: 0.9, n: 2, scope: 'order' };
  const { result } = await atDesk(async ({ memory, replies, wait }) => {
    replies.push(answer({ enabled: true, items: { a: verdict } }), answer({ enabled: true, items: { a: { ...verdict, conflict: true } } }),
      answer({ enabled: false, items: { a: verdict } }), answer({ enabled: true, items: {} }), 'fail', 'never');
    const found: unknown[] = [];
    for (let n = 0; n < 6; n += 1) {
      let told: unknown = '아직';
      void memory.follow(picture('a', n % 2 ? { key: '' } : {}), guess(n === 1 ? { conf: undefined, ai: undefined } : {})).then((one) => { told = one; });
      await wait(1499);
      found.push(told);
      await wait(1);
      found.push(told);
    }
    return [...found, await memory.follow(null, guess()), await memory.follow(picture('a'), null)];
  });
  expect(result.slice(0, 2)).toEqual([verdict, verdict]);
  expect(result.slice(10)).toEqual(['아직', null, null, null]);
});

test('사람이 고친 종류를 퍼뜨릴 그림을 묻는다', async () => {
  const { sent, result } = await atDesk(async ({ memory, replies, wait }) => {
    const mine = named('a', '정면·내부');
    const sheet = sheetOf(mine, named('b', '정면·도어'), named('c', '사진'), named('d', '사진', { src: 'user' }), named('e', '사진', {}, { locked: true }),
      named('f', '정면·내부', { src: 'user' }), picture('g'), named('h', '사진', {}, { key: '남의 그림' }));
    memory.remember(mine, guess());
    replies.push({}, answer({ enabled: true, ids: [{ id: 'c', sim: 0.8 }] }), 'fail', answer({ enabled: false, ids: [{ id: 'c', sim: 1 }] }));
    const found: unknown[] = [];
    for (const label of ['평면·상판', '정면·도어', '정면·내부', '사진'] as const) {
      const asked = memory.spread(sheet, mine, label);
      await wait(0);
      found.push(await asked);
    }
    return [...found, await memory.spread(null, mine, '사진'), await memory.spread(sheetOf(mine), mine, '사진'),
      await memory.spread(sheetOf(mine, named('z', '서랍 단면'), named('y', '정면·도어')), mine, '정면·내부')];
  });
  expect(result[0]).toEqual([{ id: 'c', sim: 0.8 }]);
  expect(String((sent[0] as unknown[])[0])).toMatch(/part-memory$/);
});

test('꺼 둔 것은 묻지도 남기지도 않는다', async () => {
  const { sent } = await atDesk(async ({ memory, wait }) => {
    const sheet = sheetOf(named('a', '사진'), named('b', '서랍 단면'));
    memory.remember(picture('a'), guess());
    memory.labelsChanged();
    await wait(3000);
    const off = [await memory.follow(picture('a'), guess()), await memory.spread(sheet, picture('a'), '평면·상판')];
    memory.init(null);
    return [...off, await memory.follow(picture('a'), guess()), await memory.spread(sheet, picture('a'), '사진')];
  }, {});
  expect(sent).toEqual([]);
});
