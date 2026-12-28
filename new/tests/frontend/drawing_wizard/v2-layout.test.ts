/** 새 화면의 배치 셈이 옛 스크립트와 숫자까지 같은지 본다. */

import { describe, expect, test } from 'vitest';
import type { Draft, Group, Inputs, LayoutInput, LayoutOptions, NamedSize, Obstacle, Pic, PicSlot, Unit } from '../../../frontend/drawing_wizard/v2/types';
import { anyBox } from './layout-kit';
import { dice, type Dice } from './part-kit';
import { sameV2 } from './v2-kit';

const AREA = { x0: 53, y0: 53, x1: 1427, y1: 848 };
const list = <T>(count: number, make: (n: number) => T): T[] => Array.from({ length: count }, (_, n) => make(n));
const pics = (roll: Dice, front: string, most: number, readable = true): Pic[] => list(roll.upTo(most + 1), (n) => (
  { id: `${front}${n}`, nw: 80 + roll.upTo(1700), nh: 80 + roll.upTo(1200), tx: readable ? roll.pick([0, 12, 18, 30]) : 0 }));
const units = (roll: Dice, front: string, most: number): Unit[] => list(roll.upTo(most + 1), (n) => (
  { members: list(roll.pick([1, 1, 2]), (m) => ({ id: `${front}${n}-${m}`, nw: 200 + roll.upTo(1500), nh: 200 + roll.upTo(900), tx: roll.pick([0, 12, 18, 30]) })) }));
const groupsOf = (roll: Dice): Group[] => (['main', 'iso', 'detail'] as const).slice(0, roll.upTo(4)).map((key) => ({ key, units: units(roll, key, 4) }));
const obstaclesOf = (roll: Dice, most: number): Obstacle[] => list(roll.upTo(most + 1), () => anyBox(roll, 260, 200));
const texts = (roll: Dice, front: string, most: number): NamedSize[] => list(roll.upTo(most + 1), (n) => (
  { id: `${front}${n}`, w: 20 + roll.upTo(roll.pick([90, 240])), h: 25 * (1 + roll.upTo(5)) }));
const ORDER_BOX: Obstacle = { x: 1064, y: 40, w: 376, h: 200, corner: true };

describe('늘어놓기', () => {
  test('묶음 크기 · 한 줄 · 세로 쌓기 · 여러 칸 · 줄 나누기', async () => {
    const seen = await sameV2(({ pack }) => {
      const roll = dice(51);
      return list(500, () => {
        const items = pics(roll, 'p', 7), some = units(roll, 'u', 5), same = roll.next() < 0.6, W = roll.pick([90, 400, 900, 1374]), H = roll.pick([60, 200, 500, 795]);
        const t = same ? roll.next() : 20 + roll.upTo(500);
        return [some.map((u) => [pack.unitH(u), pack.block(u, t, same)]), some.length ? pack.tCap(some, same) : 0, pack.row(items, W, H, same), pack.row(some, Infinity, H, same),
          pack.stack(items, W, H, same), pack.shelves(groupsOf(roll), W, H, same, roll.next() < 0.3, roll.pick([0, 0, t])),
          pack.stack(pack.rows(items, 2, same), Infinity, H, same), pack.rows(some, 3, same)] as const;
      });
    });
    expect(seen.some((one) => one[5] === null) && seen.some((one) => one[5] && one[5].slots.length === 3)).toBe(true);
  });

  test('이분 탐색은 되는 가장 큰 값을 찾는다', async () => {
    const seen = await sameV2(({ pack }) => [pack.search(0, () => true), pack.search(-1, () => true), pack.search(2, () => true), pack.search(2, (t) => t < 1.3), pack.search(2, () => false)]);
    expect(seen.map((one) => Math.round(one * 100) / 100)).toEqual([0, 0, 2, 1.3, 0]);
  });

  test('장애물을 비켜 갈 자리 · 틀을 잴 칸 · 닿음 · 글자 흐름', async () => {
    await sameV2(({ pack }) => {
      const roll = dice(52);
      return list(500, () => {
        const obs = obstaclesOf(roll, 4).concat(roll.next() < 0.3 ? [ORDER_BOX] : []), { x, y, w, h } = anyBox(roll, 1200, 700);
        const moves = list(roll.upTo(4), (n) => ({ id: `m${n}`, ...anyBox(roll) })), res: Draft = { template: 'band', moves, slots: [] };
        return [pack.room(x, y, w, h, obs, groupsOf(roll), roll.next() < 0.6), pack.areas(AREA, obs), pack.hits(res, obs), pack.corner({ obstacles: obs }, AREA),
          pack.flow(texts(roll, 'n', 8), roll.pick([200, 500]), roll.pick([0, 8, 16]))];
      });
    });
  });
});

describe('빈자리 채우기', () => {
  test('모든 묶음', async () => {
    expect(await sameV2(({ fill }) => [fill.subsets([]), fill.subsets(['detail', 'plan']), fill.BLANK_W, fill.PHOTO_H]))
      .toEqual([[[]], [[], ['detail'], ['plan'], ['detail', 'plan']], 1, 200]);
  });

  test('작은 칸을 큰 그림 칸 빈자리에 놓기와 빈자리 벌점', async () => {
    const seen = await sameV2(({ fill }) => {
      const roll = dice(53);
      return list(500, () => {
        const big = units(roll, 'b', 2), members = big.flatMap((u) => u.members), detail = pics(roll, 'd', 3), plan = pics(roll, 'q', 2), photo = pics(roll, 's', 1);
        const byId: Inputs['byId'] = {};
        ([[members, 'main'], [detail, 'detail'], [plan, 'plan'], [photo, 'photo']] as const).forEach(([some, slot]) => some.forEach((m) => { byId[m.id] = { ...m, slot }; }));
        const inp: Inputs = { photo, detail, plan, unsorted: [], units: [], bom: [], notes: [], stamp: null, base: {}, obstacles: obstaclesOf(roll, 2), area: AREA, full: AREA, byId };
        const small = roll.pick([0.1, 0.3, 0.5]), res: Draft = { template: 'band', slots: [{ key: 'main', ...anyBox(roll) }],
          moves: [...members, ...photo].map((m) => ({ id: m.id, x: 60 + roll.upTo(700), y: 60 + roll.upTo(400), w: Math.round(m.nw * small), h: Math.round(m.nh * small) })) };
        const keys = (['detail', 'plan'] as PicSlot[]).filter(() => roll.next() < 0.8), ok = fill.place(res, inp, keys, anyBox(roll, 1300, 750), roll.next() < 0.6, [{ key: 'main', units: big }]);
        return { ok, res: ok ? res : null, cost: fill.penalty(res, inp), blank: fill.blank(res, AREA, inp.obstacles) };
      });
    });
    expect(seen.some(({ res }) => res?.fillKeys?.length === 2)).toBe(true);
    expect(new Set(seen.map(({ ok }) => ok)).size).toBe(2);
  });
});

/** 배치에 넣을 것을 지어낸다. */
function anyInput(roll: Dice): LayoutInput {
  const hasBig = roll.next() < 0.85, readable = roll.next() < 0.7;
  const big = hasBig ? units(roll, 'm', 3).map((u, n) => ({ ...u, slot: roll.next() < 0.3 && n ? 'iso' as const : 'main' as const })) : [];
  const input: LayoutInput = {
    photo: pics(roll, 's', roll.pick([0, 1, 3]), false), detail: pics(roll, 'd', roll.pick([0, 2, 5]), readable), plan: pics(roll, 'q', roll.pick([0, 1, 2]), readable),
    unsorted: pics(roll, 'x', roll.pick([0, 0, 2, 6]), false), units: big, bom: texts(roll, 'b', roll.pick([0, 3, 6])), notes: texts(roll, 'n', roll.pick([0, 2, 5])),
    stamp: roll.next() < 0.3 ? { id: 'st', w: 60 + roll.upTo(200), h: roll.pick([30, 60, 150]) } : null, base: {},
    obstacles: (roll.next() < 0.3 ? obstaclesOf(roll, 3) : []).concat(roll.next() < 0.3 ? [ORDER_BOX] : []),
  };
  const shown = [...input.photo, ...input.detail, ...input.plan, ...input.unsorted, ...big.flatMap((u) => u.members)];
  if (roll.next() < 0.6) shown.forEach((m) => { if (roll.next() < 0.95) input.base[m.id] = { w: 100, h: roll.pick([0, 60, 120, 200, 320]) }; });
  return input;
}

const anyOptions = (roll: Dice): LayoutOptions => ({ sameScale: roll.pick([undefined, true, true, false]), photoFirst: roll.pick([undefined, true, false]), hero: roll.pick([undefined, true, false]),
  heroSize: roll.pick([0, 0, 0, 140, 900]), prefer: roll.pick(['', '', 'band', 'column', undefined]), minText: roll.pick([undefined, undefined, 0, 11]) });

describe('틀 고르기', () => {
  test.each([61, 62, 63])('띠형과 기둥형의 자리 · 점수 · 추천 (%i)', async (seed) => {
    const seen = await sameV2(({ layout }) => {
      const roll = dice(seed);
      return list(30, () => layout.compute(anyInput(roll), anyOptions(roll)));
    });
    const frames = seen.flatMap(({ band, column }) => [band, column]).filter((one) => one !== null);
    expect(new Set(seen.map(({ rec }) => rec).filter(Boolean))).toEqual(new Set(['band', 'column']));
    expect(frames.some(({ hero }) => hero) && frames.some(({ fillKeys }) => fillKeys) && frames.some(({ crowded }) => crowded) && frames.some(({ crowded }) => !crowded)).toBe(true);
    expect(seen.some(({ best, rec }) => best !== rec)).toBe(true);
  });

  test('놓을 것이 없는 시트와 글자만 있는 시트', async () => {
    const empty: LayoutInput = { photo: [], detail: [], plan: [], unsorted: [], units: [], bom: [], notes: [], stamp: null, base: {}, obstacles: [] };
    const [nothing, words] = await sameV2(({ layout }) => [layout.compute(empty, {}), layout.compute({ ...empty, bom: [{ id: 'b', w: 80, h: 100 }], stamp: { id: 'st', w: 90, h: 30 } }, {})]);
    expect([nothing!.best, words!.band!.moves.map(({ id }) => id)]).toEqual(['band', ['b', 'st']]);
  });

  test('발주 리스트 칸이 오른쪽 위에 있으면 강조 문구가 비켜 간다', async () => {
    const seen = await sameV2(({ layout }) => {
      const roll = dice(65);
      return list(25, () => layout.compute({ ...anyInput(roll), stamp: { id: 'st', w: 60 + roll.upTo(500), h: 30 }, bom: texts(roll, 'b', 7), obstacles: [ORDER_BOX] }, {}));
    });
    const stamps = seen.flatMap(({ band, column }) => [band, column]).flatMap((one) => one?.moves.filter(({ id }) => id === 'st') ?? []);
    expect(stamps.length).toBeGreaterThan(10);
    expect(stamps.filter(({ x, y, w }) => x + w > ORDER_BOX.x && y < ORDER_BOX.y + ORDER_BOX.h)).toEqual([]);
  });

  test('어느 틀에도 못 들어가면 추천하지 않는다', async () => {
    const blocked: Obstacle[] = [{ x: 0, y: 0, w: 1480, h: 900 }], photo = [{ id: 's', nw: 800, nh: 600, tx: 0 }];
    const out = await sameV2(({ layout }) => layout.compute({ photo, detail: [], plan: [], unsorted: [], units: [{ slot: 'main', members: [{ id: 'm', nw: 900, nh: 700, tx: 20 }] }], bom: [], notes: [], stamp: null, base: {}, obstacles: blocked }, {}));
    expect([out.band, out.column, out.rec]).toEqual([null, null, '']);
  });

  test('기둥형이 아주 조금만 나으면 띠형을 추천한다', async () => {
    const near: LayoutInput = { photo: [], detail: [{ id: 'd', nw: 300, nh: 300, tx: 0 }], plan: [], unsorted: [], units: [{ slot: 'main', members: [{ id: 'm', nw: 1500, nh: 700, tx: 0 }] }], bom: [], notes: [], stamp: null, base: {}, obstacles: [] };
    const { band, column, rec } = await sameV2(({ layout }) => layout.compute(near, { hero: false })), gap = column!.score - band!.score;
    expect([gap > 0, gap < 0.005, rec]).toEqual([true, true, 'band']);
  });

  test('화면이 함께 쓰는 치수', async () => {
    expect(await sameV2(({ layout: { AREA: area, COLGAP, CROWD_PCT, HEAD_MIN_W, MIN_TEXT, NOTE_PAD_X, NOTE_PAD_Y, STAMP_PAD }, pack: { GAP, HEAD, MAX_UP } }) => (
      [area, COLGAP, CROWD_PCT, HEAD_MIN_W, MIN_TEXT, NOTE_PAD_X, NOTE_PAD_Y, STAMP_PAD, GAP, HEAD, MAX_UP]))).toEqual([AREA, 18, 0.6, 132, 8, 7, 3, 10, 16, 24, 1.25]);
  });
});
