/** 딱지 자리와 잉크 · 빗금 재기가 옛 스크립트와 같은 답을 내는지 본다. */

import { describe, expect, test } from 'vitest';
import { dice, fakeCanvas, loadedPicture, sameParts, type Dice } from './part-kit';

/** 바탕 · 옅은 회색 · 검은 줄이 섞인 점. */
function speckled(roll: Dice, w: number, h: number): number[] {
  const line = roll.upTo(h);
  return Array.from({ length: w * h }, (_, k) => {
    const ink = Math.floor(k / w) === line ? 0 : roll.pick([255, 255, 255, 200, 160, 60]);
    return [ink, ink, roll.pick([ink, 90]), roll.pick([255, 255, 128, 0])];
  }).flat();
}

const box = (roll: Dice, wide = 400): { x: number; y: number; w: number; h: number } => (
  { x: roll.upTo(1200), y: roll.upTo(800), w: 40 + roll.upTo(wide), h: 30 + roll.upTo(wide) });

describe('딱지 자리', () => {
  test('그림 · 양식 칸 · 먼저 놓은 딱지를 피해 고른 자리', async () => {
    const seen = await sameParts(({ spot }) => {
      const roll = dice(11);
      return Array.from({ length: 60 }, () => {
        const pics = Array.from({ length: 1 + roll.upTo(7) }, (_, n) => ({
          id: `p${n}`, r: box(roll), ink: roll.next() < 0.3 ? null : spot.inkFromPixels(speckled(roll, 40, 24), 40, 24) }));
        const items = pics.map(({ id }) => ({ id, fw: roll.pick([0, 90, 140, 180]), sw: roll.pick([0, 50, 90]), bh: roll.pick([0, 20, 24]),
          g: roll.pick([0, 6]), photo: roll.next() < 0.2 }));
        return spot.place(pics, [...items, { id: '없는 그림', fw: 90, sw: 40, bh: 20 }], [box(roll), box(roll)],
          roll.pick([undefined, { w: 1478, h: 1040 }]));
      });
    });
    const spots = seen.flatMap((one) => Object.values(one));
    expect(spots.some((one) => one.short) && spots.some((one) => !one.short)).toBe(true);
  });

  test('같은 자리에 겹친 그림의 딱지도 서로 덮지 않는다', async () => {
    const spots = await sameParts(({ spot }) => {
      const r = { x: 300, y: 300, w: 400, h: 200 }, ids = ['a', 'b', 'c', 'd'];
      return spot.place(ids.map((id) => ({ id, r, ink: null })), ids.map((id) => ({ id, fw: 120, sw: 60, bh: 20, g: 6 })), []);
    });
    expect(new Set(Object.values(spots).map(({ x, y }) => `${x},${y}`)).size).toBe(4);
  });

  test('딱지 크기 배율', async () => {
    expect(await sameParts(({ spot }) => [0, 0.3, 0.8, 0.9, 1, 2, NaN].map(spot.badgeScale))).toEqual([1, 0.8, 0.8, 0.9, 1, 1, 1]);
  });
});

describe('잉크와 빗금', () => {
  test('점에서 잰 잉크 지도와 네모에 든 잉크', async () => {
    await sameParts(({ spot, pair }) => {
      const roll = dice(12);
      return Array.from({ length: 40 }, () => {
        const w = 1 + roll.upTo(50), h = 1 + roll.upTo(40), dots = speckled(roll, w, h), ink = spot.inkFromPixels(dots, w, h);
        const pic = { r: { x: 10, y: 20, w: 200, h: 100 }, ink };
        const plain = { ...pic, ink: ink && { w: ink.w, h: ink.h, v: ink.v } };
        const cover = ([undefined, 'v', 't'] as const).flatMap((key) => [pic, plain, { ...pic, ink: null }, { ...pic, r: { x: 0, y: 0, w: 0, h: 5 } }]
          .map((one) => spot.inkCover(one, 40, 30, 90 + roll.upTo(200), 70, key)));
        return [ink, cover, pair.hatchFromPixels(dots, w, h)];
      });
    });
  });

  test('크기가 없거나 점이 모자라면 재지 않는다', async () => {
    expect(await sameParts(({ spot }) => [spot.inkFromPixels(null, 4, 4), spot.inkFromPixels([1], 4, 4), spot.inkFromPixels([], 0, 4)]))
      .toEqual([null, null, null]);
  });

  test('아직 불러오지 않은 그림은 불러온 뒤에 다시 잰다', async () => {
    const [before, after] = await sameParts(({ spot }) => {
      fakeCanvas();
      let width = 0;
      const img = loadedPicture(0, 8);
      Object.defineProperty(img, 'width', { get: () => width });
      const first = spot.inkGrid(img);
      width = 12;
      return [first, spot.inkGrid(img)];
    });
    expect([before, after?.w]).toEqual([null, 3]);
  });

  test('그림을 줄여 그리는 크기와 차례, 한 번만 재는 것', async () => {
    const seen = await sameParts(({ spot, pair }) => {
      const drawn = fakeCanvas(), roll = dice(13);
      const dots = loadedPicture(3000, 900, () => roll.pick([0, 180, 255])), small = loadedPicture(20, 10, (at) => at % 7 * 40);
      const broken = document.createElement('img'), empty = loadedPicture(0, 0), canvas = document.createElement('canvas');
      Object.defineProperties(broken, { naturalWidth: { value: 30 }, naturalHeight: { value: 30 } });
      const found = [dots, dots, small, broken, broken, empty, canvas].map((img) => [spot.inkGrid(img), pair.hatchFromImage(img)]);
      return { found, drawn, none: spot.inkGrid(null) };
    });
    expect(seen.found[0]).toEqual([expect.objectContaining({ w: 64, h: 20 }), expect.any(Number)]);
    expect(seen.found[3]).toEqual([null, null]);
    expect(seen.drawn.filter((one) => JSON.stringify(one) === '["읽는다",0,0,256,77]')).toHaveLength(1);
  });
});
