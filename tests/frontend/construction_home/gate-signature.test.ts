import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { ATTACHMENTS, errorOf, EVIDENCE, expectSame, good, NOW, saved, STRUCTURED } from './gate-support';
import type { World } from './gate-support';

const SAVE = '[data-foms-cgate-sign-save]';
const CLEAR = '[data-foms-cgate-sign-clear]';
const PAD = '[data-foms-cgate-canvas]';
const stateOf = (world: World): string => need(world.sheet, '[data-foms-cgate-sign-state]').textContent ?? '';
const at = (clientX: number, clientY: number) => ({ clientX, clientY, pointerId: 1 });

async function sign(world: World): Promise<void> {
  await world.fire(need(world.sheet, PAD), 'pointerdown', at(20, 30));
  await world.fire(document.body, 'pointermove', at(40, 50));
  await world.fire(document.body, 'pointerup', at(40, 50));
}

function accept(world: World): void {
  world.server.on(ATTACHMENTS, () => json({ success: true, attachment: { id: 31 } }));
  world.server.on(EVIDENCE, () => good({ after: [1, 2], signature_att_id: 31 }));
}

test('화면 크기에 맞춰 선을 긋고, 뗀 뒤에는 따라 그리지 않는다', async () => {
  const { pen, prevented } = await expectSame(async (world) => {
    await world.open();
    expect(stateOf(world)).toBe('받기 전');
    await sign(world);
    await world.fire(document.body, 'pointermove', at(90, 90));
    expect(stateOf(world)).toBe('저장 전');
    world.keep();
    await world.fire(need(world.sheet, PAD), 'pointerdown', at(50, 50));
    await world.fire(document.body, 'pointercancel');
    await world.fire(document.body, 'pointermove', at(90, 90));
    await world.fire(need(world.sheet, '[data-foms-cgate-note]'), 'pointerdown', at(1, 1));
  });
  expect(pen).toContainEqual(['moveTo', 20, 20]);
  expect(pen.filter((each) => Array.isArray(each) && each[0] === 'lineTo')).toEqual([['lineTo', 60, 60]]);
  expect(prevented).toEqual([true, false, false, false, true, false, false, false]);
});

test('화면에 자리가 없는 칸에서는 그림 크기 그대로 긋는다', async () => {
  const { pen } = await expectSame(async (world) => {
    await world.open();
    need(world.sheet, PAD).getBoundingClientRect = () => ({ left: 0, top: 0, width: 0, height: 0 }) as DOMRect;
    await sign(world);
  });
  expect(pen).toContainEqual(['moveTo', 20, 30]);
});

test('손가락을 붙들지 못하는 기기에서도 그린다', async () => {
  await expectSame(async (world) => {
    await world.open();
    need<HTMLCanvasElement>(world.sheet, PAD).setPointerCapture = () => { throw new Error('붙들 수 없음'); };
    await sign(world);
    expect(stateOf(world)).toBe('저장 전');
  });
});

test('흰 바탕에 옮긴 그림을 올리고 서명 증빙에 넣는다', async () => {
  const { requests, pen } = await expectSame(async (world) => {
    accept(world);
    await world.open();
    await sign(world);
    await world.tap(SAVE);
    expect([stateOf(world), errorOf(world)]).toEqual(['받음', '']);
    expect(need<HTMLButtonElement>(world.sheet, SAVE).disabled).toBe(false);
  });
  expect(requests.slice(1)).toEqual([
    { url: '/api/orders/77/attachments', method: 'POST', credentials: 'same-origin', headers: {}, body: [['file', `signature_77_${NOW.getTime()}.png`, 'image/png', 6], ['category', 'construction']] },
    { url: '/api/orders/77/construction/evidence', method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: '{"kind":"signature","attachment_id":31}' },
  ]);
  expect(pen.slice(-4)).toEqual([['fillStyle=', '#ffffff'], ['fillRect', 0, 0, 600, 200], ['drawImage', '600x200', 0, 0], ['toBlob', 'image/png']]);
});

test('그리지 않았거나 이미 저장했으면 보내지 않고, 다시 그리면 또 저장한다', async () => {
  await expectSame(async (world) => {
    accept(world);
    await world.open();
    await world.tap(SAVE);
    expect(errorOf(world)).toBe('서명을 먼저 입력하세요.');
    world.keep();
    await sign(world);
    await world.tap(SAVE);
    await world.tap(SAVE);
    expect(errorOf(world)).toBe('서명은 이미 저장했습니다.');
    world.keep();
    expect(world.server.sentTo(ATTACHMENTS)).toHaveLength(1);
    await sign(world);
    await world.tap(SAVE);
    expect(world.server.sentTo(ATTACHMENTS)).toHaveLength(2);
  });
});

test('지우면 그리기 전으로 돌아가고, 저장해 둔 서명은 그대로 받음이다', async () => {
  const { pen } = await expectSame(async (world) => {
    await world.open();
    await sign(world);
    await world.tap(CLEAR);
    expect(stateOf(world)).toBe('받기 전');
    await world.tap(SAVE);
    expect(errorOf(world)).toBe('서명을 먼저 입력하세요.');
    world.keep();
    world.server.on(STRUCTURED, () => saved({ signature_att_id: 9 }));
    await world.open();
    await sign(world);
    await world.tap(CLEAR);
    expect(stateOf(world)).toBe('받음');
  });
  expect(pen).toContainEqual(['clearRect', 0, 0, 600, 200]);
});

test('주문 번호가 없는 창에서는 저장하지 않는다', async () => {
  const { requests } = await expectSame(async (world) => { await sign(world); await world.tap(SAVE); });
  expect(requests).toEqual([]);
});

test('그림을 만들지 못하면 까닭을 보이고 다시 누를 수 있다', async () => {
  await expectSame(async (world) => {
    await world.open();
    await sign(world);
    await world.tap(SAVE);
    expect(errorOf(world)).toBe('서명 이미지를 생성하지 못했습니다.');
    expect(need<HTMLButtonElement>(world.sheet, SAVE).disabled).toBe(false);
  }, { noPicture: true });
});

const REFUSALS: [string, Reply][] = [
  ['400', () => json({ success: false, error: '그림이 아닙니다.' }, 400)],
  ['403', () => json({ success: false, message: '권한이 없습니다.' }, 403)],
  ['409', () => json({ success: false, error: '그사이 바뀌었습니다.' }, 409)],
  ['까닭 없는 500', () => json({ success: false }, 500)],
  ['성공인데 첨부가 없음', () => json({ success: true })],
  ['성공인데 첨부 없이 글만 있음', () => json({ success: true, message: '받았습니다.' })],
  ['오류 화면', () => page(502)],
  ['끊김', () => cut],
];

test.each(REFUSALS)('올리지 못하면 그린 서명을 남겨 다시 저장할 수 있다: %s', async (_, reply) => {
  for (const withoutWrite of [false, true]) {
    await expectSame(async (world) => {
      world.server.on(ATTACHMENTS, reply);
      await world.open();
      await sign(world);
      await world.tap(SAVE);
      expect(errorOf(world)).not.toBe('');
      expect(world.server.sentTo(EVIDENCE)).toEqual([]);
      world.keep();
      accept(world);
      await world.tap(SAVE);
      expect([stateOf(world), errorOf(world)]).toEqual(['받음', '']);
    }, { withoutWrite });
  }
});

test.each(REFUSALS.filter(([name]) => !name.startsWith('성공')))('증빙에 넣지 못해도 까닭을 보인다: %s', async (_, reply) => {
  for (const withoutWrite of [false, true]) {
    await expectSame(async (world) => {
      accept(world);
      world.server.on(EVIDENCE, reply);
      await world.open();
      await sign(world);
      await world.tap(SAVE);
      expect(errorOf(world)).not.toBe('');
      expect(stateOf(world)).toBe('저장 전');
    }, { withoutWrite });
  }
});

test('저장하는 동안 또 눌러도 한 번만 올라간다', async () => {
  const late = [delayed(), delayed()];
  let turn = 0;
  await expectSame(async (world) => {
    const answer = late[turn++];
    if (!answer) throw new Error('답이 모자랍니다.');
    accept(world);
    world.server.on(ATTACHMENTS, () => answer.reply);
    await world.open();
    await sign(world);
    await world.tap(SAVE);
    expect(need<HTMLButtonElement>(world.sheet, SAVE).disabled).toBe(true);
    world.keep();
    await world.tap(SAVE);
    answer.send(json({ success: true, attachment: { id: 31 } }));
    await world.wait(0);
    expect(world.server.sentTo(ATTACHMENTS)).toHaveLength(1);
  });
});
