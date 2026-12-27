import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { expectSame } from './gate-support';
import type { World } from './gate-support';

const finger = (clientY: number) => ({ touches: [{ clientY }] });
const panelOf = (world: World): HTMLElement => need(world.sheet, '.foms-cgate-sheet__panel');

/** 손가락을 대고 여러 자리를 지나 뗀다. 지날 때마다 모습을 적는다. */
async function swipe(world: World, stops: number[], { from = '.foms-cgate-sheet__title', ms = 400, end = 'touchend' } = {}): Promise<void> {
  const target = need(world.sheet, from);
  await world.fire(target, 'touchstart', finger(100));
  for (const y of stops) {
    await world.fire(target, 'touchmove', finger(100 + y));
    world.keep();
  }
  await world.wait(ms);
  await world.fire(target, end, { touches: [] });
  world.keep();
}

test.each([
  ['90px 까지 천천히', [30, 90], 2000, true],
  ['89px 까지 천천히', [30, 89], 2000, false],
  ['41px 을 빠르게', [41], 68, true],
  ['41px 을 덜 빠르게', [41], 69, false],
  ['40px 을 빠르게', [40], 1, false],
  ['내렸다가 다시 올림', [100, 20], 2000, false],
  ['7px 만', [7], 10, false],
])('쓸어내린 만큼과 빠르기로 닫을지 정한다: %s', async (_, stops, ms, closes) => {
  await expectSame(async (world) => {
    await world.open();
    await swipe(world, stops, { ms });
    expect(world.sheet.hidden).toBe(closes);
    await world.wait(199);
    world.keep();
    await world.wait(1);
    expect(panelOf(world).style.getPropertyValue('--foms-cgate-drag')).toBe('');
  });
});

test('끄는 동안 창이 손가락을 따라오고 뒤 화면은 움직이지 않는다', async () => {
  const { prevented } = await expectSame(async (world) => {
    await world.open();
    const target = need(world.sheet, '.foms-cgate-sheet__title');
    await world.fire(target, 'touchstart', finger(100));
    await world.fire(target, 'touchmove', finger(150));
    expect(panelOf(world).style.getPropertyValue('--foms-cgate-drag')).toBe('50px');
    expect(panelOf(world).classList.contains('is-dragging')).toBe(true);
    await world.fire(target, 'touchmove', finger(60));
    expect(panelOf(world).style.getPropertyValue('--foms-cgate-drag')).toBe('0px');
  });
  expect(prevented).toEqual([false, true, true]);
});

test('위로 먼저 밀면 그 손짓은 창 안 움직이기로 본다', async () => {
  await expectSame(async (world) => {
    await world.open();
    await swipe(world, [-5, 200]);
    expect(world.sheet.hidden).toBe(false);
    await swipe(world, [-4, 200]);
    expect(world.sheet.hidden).toBe(true);
  });
});

test.each(['[data-foms-cgate-canvas]', '[data-foms-cgate-note]', '[data-foms-cgate-input="after"]', '.foms-cgate-sheet__backdrop'])('%s 에서 시작한 손짓으로는 닫히지 않는다', async (from) => {
  await expectSame(async (world) => {
    await world.open();
    await swipe(world, [200], { from });
    expect(world.sheet.hidden).toBe(false);
  });
});

test('창 안을 올려 둔 채이거나 손가락이 둘이면 끌지 않는다', async () => {
  await expectSame(async (world) => {
    await world.open();
    panelOf(world).scrollTop = 30;
    await swipe(world, [200]);
    panelOf(world).scrollTop = 0;
    const target = panelOf(world);
    const two = { touches: [{ clientY: 100 }, { clientY: 100 }] };
    await world.fire(target, 'touchstart', two);
    await world.fire(target, 'touchmove', finger(300));
    await world.fire(target, 'touchend', { touches: [] });
    await world.fire(target, 'touchstart', finger(100));
    await world.fire(target, 'touchmove', { touches: [{ clientY: 300 }, { clientY: 300 }] });
    await world.fire(target, 'touchend', { touches: [] });
    expect(world.sheet.hidden).toBe(false);
  });
});

test('손짓이 끊겨도(touchcancel) 많이 내렸으면 닫는다', async () => {
  await expectSame(async (world) => {
    await world.open();
    await swipe(world, [120], { end: 'touchcancel' });
    expect(world.sheet.hidden).toBe(true);
  });
});

test('창이 닫혀 있으면 손짓을 막지 않고, 끄는 도중 Escape 로 닫으면 자국이 남지 않는다', async () => {
  const { prevented } = await expectSame(async (world) => {
    await swipe(world, [120]);
    await world.open();
    await world.fire(panelOf(world), 'touchstart', finger(100));
    await world.fire(panelOf(world), 'touchmove', finger(150));
    await world.fire(document, 'keydown', { key: 'Escape' });
    world.keep();
    await world.fire(panelOf(world), 'touchmove', finger(180));
    await world.fire(panelOf(world), 'touchend', { touches: [] });
  });
  expect(prevented).toEqual([false, false, false, false, true, false, false, false]);
});
