/** 자동 배치와 시트 나누기의 셈이 옛 스크립트와 숫자까지 같은지 본다. */

import { describe, expect, test } from 'vitest';
import type { LayoutPicture } from '../../../frontend/drawing_wizard/part/layout-groups';
import { AREA, anyBox, anyPictures, sameLayout } from './layout-kit';
import { dice, type Dice } from './part-kit';

const some = (roll: Dice, most: number): ReturnType<typeof anyBox>[] => Array.from({ length: roll.upTo(most + 1) }, () => anyBox(roll));
const reserveOf = (roll: Dice): ReturnType<typeof anyBox> | null => (
  roll.next() < 0.5 ? { x: 900 + roll.upTo(400), y: AREA.y0, w: 530 - roll.upTo(400), h: 150 + roll.upTo(500) } : null);
const picture = (id: string, label: string, nw: number, nh: number, tx = 0): LayoutPicture => ({ id, label, nw, nh, tx });

describe('자리 셈', () => {
  test('겹침 · 빈 구간 · 빈 칸 · 빼기 · 고르기', async () => {
    await sameLayout(({ pack }) => {
      const roll = dice(21);
      return Array.from({ length: 300 }, () => {
        const blocks = some(roll, 7), a = anyBox(roll), b = roll.next() < 0.2 ? { ...a, x: a.x + a.w } : anyBox(roll);
        const free = pack.freeRects(AREA, blocks, roll.pick([undefined, 0, 8, 16]));
        const picked = (['left', 'fit', 'top'] as const).map((mode) => pack.pick(free, 5 + roll.upTo(500), 5 + roll.upTo(300), mode));
        const doubled = pack.cut([...free, ...free, { ...a }], b);
        return [pack.hit(a, b), pack.segments(AREA, roll.upTo(900), roll.upTo(300), blocks), free, picked, doubled];
      });
    });
  });

  test('줄 놓기와 줄에 다 들어가는 가장 큰 배율', async () => {
    const seen = await sameLayout(({ pack }) => {
      const roll = dice(22);
      return Array.from({ length: 400 }, () => {
        const units = Array.from({ length: roll.upTo(8) }, (_, u) => ({ name: u, members: Array.from({ length: 1 + roll.upTo(2) }, (__, m) => (
          { id: `${u}-${m}`, nw: 20 + roll.upTo(1500), nh: 20 + roll.upTo(900) })) }));
        const blocks = some(roll, 5), y0 = roll.pick([AREA.y0, 300, 700]), gap = roll.pick([8, 16]);
        return [pack.shelves(units, roll.next(), AREA, blocks, y0, gap, roll.next() < 0.6), pack.maxScale(units, AREA, blocks, y0, gap, 1.25)] as const;
      });
    });
    const rows = seen.map(([one]) => one);
    expect(rows.some((one) => one === null) && rows.some((one) => one && one.rest.length > 0) && rows.some((one) => one && one.bands.length > 2)).toBe(true);
  });
});

describe('그림 묶기', () => {
  test('무리와 짝, 짐작한 이름', async () => {
    const seen = await sameLayout(({ groups }) => {
      const roll = dice(23);
      return [groups(null), groups([null, picture('크기 없음', '사진', 0, 10)]), ...Array.from({ length: 500 }, () => groups(anyPictures(roll, 12)))];
    });
    const guesses = new Set(seen.flatMap((one) => Object.values(one.guess)));
    expect(guesses).toEqual(new Set(['정면·내부', '정면·도어', '입체·내부', '입체·도어']));
  });

  test('부품으로 짐작한 그림도 정면 내부와 크기가 같으면 도어 자리에 놓는다', async () => {
    const [g] = await sameLayout(({ groups }) => [groups([picture('a', '부품 상세', 800, 600), picture('b', '정면·내부', 805, 598)])]);
    expect([g!.guess, g!.units[0]!.members.map(({ id }) => id)]).toEqual([{ a: '정면·도어' }, ['b', 'a']]);
  });
});

describe('자동 배치', () => {
  test('글자를 지키는 틀과 글자가 작은 틀, 빨리 묻기', async () => {
    const seen = await sameLayout(({ layout }) => {
      const roll = dice(24);
      return Array.from({ length: 160 }, () => {
        const items = anyPictures(roll, roll.pick([3, 7, 14])), reserve = reserveOf(roll);
        return layout.arrange(items, AREA, some(roll, 3).map((one) => ({ ...one, w: one.w / 3, h: one.h / 3 })),
          { reserve, minText: roll.pick([undefined, 0, 8, 11]), probe: roll.next() < 0.25 });
      });
    });
    expect(new Set(seen.map(({ why }) => why))).toEqual(new Set(['', 'text', undefined]));
  });

  test('현장 사진이 많아 사진만 작아지면 그 높이를 알린다', async () => {
    const done = await sameLayout(({ layout }) => layout.arrange(
      [picture('a', '정면·내부', 1200, 700, 14), ...Array.from({ length: 30 }, (_, n) => picture(`s${n}`, '사진', 900, 1200))], AREA, [], {}));
    expect(done).toMatchObject({ crowded: true, why: 'photo', photo: expect.any(Number) });
    expect(done.photo).toBeLessThan(120);
  });

  test('그림 몇 장과 사진 여러 장', async () => {
    const seen = await sameLayout(({ layout }) => {
      const roll = dice(26);
      return Array.from({ length: 40 }, () => layout.arrange([...anyPictures(roll, 3).map((one) => ({ ...one, tx: 20 })),
        ...Array.from({ length: 12 + roll.upTo(26) }, (_, n) => picture(`s${n}`, '사진', 600 + roll.upTo(600), 900 + roll.upTo(400)))], AREA, [],
        { reserve: reserveOf(roll) }));
    });
    expect(new Set(seen.map(({ why }) => why))).toEqual(new Set(['', 'text', 'photo']));
  });

  test('자재표 자리가 넓은 시트의 큰 그림들', async () => {
    const seen = await sameLayout(({ layout }) => {
      const roll = dice(27);
      return Array.from({ length: 220 }, () => {
        const tx = roll.pick([0, 0, 18]), sizes = [[1500, 900], [900, 900], [600, 1100 + roll.upTo(300)]] as const;
        const items = Array.from({ length: 2 + roll.upTo(tx ? 7 : 40) }, (_, n) => {
          const [nw, nh] = roll.pick(sizes);
          return picture(`p${n}`, roll.pick(['정면·내부', '정면·도어', '사이드뷰', '입체·내부', '평면·상판']), nw, nh, tx);
        });
        return layout.arrange(items, AREA, [], { reserve: { x: 700 + roll.upTo(600), y: AREA.y0, w: 730, h: 200 + roll.upTo(400) } });
      });
    });
    expect(new Set(seen.map(({ why }) => why))).toEqual(new Set(['', 'text']));
  });

  test('어디에도 안 들어가면 가장 큰 빈 칸에 바둑판으로 놓는다', async () => {
    const [many, tiny] = await sameLayout(({ layout }) => {
      const pictures = Array.from({ length: 100 }, (_, n) => picture(`p${n}`, '사진', 900, 1200));
      pictures.push(picture('tiny', '사진', 6, 5));
      const narrow = { x0: 0, y0: 0, x1: 300, y1: 210 };
      return [layout.arrange(pictures, narrow, [], {}), layout.arrange(pictures, { x0: 0, y0: 0, x1: 41, y1: 41 }, [], {})];
    });
    expect([many!.scale, many!.placed.length, tiny!.placed]).toEqual([0, 101, []]);
  });

  test('칸이 없거나 좁거나 그림이 없으면 아무것도 놓지 않는다', async () => {
    const seen = await sameLayout(({ layout, limits }) => {
      const one = [picture('a', '사진', 10, 10)], full = { x: 0, y: 0, w: 2000, h: 2000 };
      return [[limits.MIN_TEXT, limits.PHOTO_MIN], layout.arrange(one, null, null), layout.arrange(one, { x0: 0, y0: 0, x1: 40, y1: 500 }, null),
        layout.arrange(one, { x0: 0, y0: 0, x1: 500, y1: 40 }, null), layout.arrange([], AREA, null), layout.arrange(one, AREA, [full])];
    });
    expect(seen[0]).toEqual([8, 120]);
  });

  test('글자를 하나도 모르는데 줄이 낮으면 너무 작은 것으로 본다', async () => {
    const done = await sameLayout(({ layout }) => layout.arrange(
      Array.from({ length: 40 }, (_, n) => picture(`p${n}`, '정면·내부', 1600, 500 + n * 30)), AREA, [], {}));
    expect(done).toMatchObject({ crowded: true, why: 'text', minText: null });
  });
});

describe('시트 나누기', () => {
  test('시트마다 담는 그림과 종류마다 센 수', async () => {
    const seen = await sameLayout(({ split }) => {
      const roll = dice(25);
      return Array.from({ length: 45 }, () => {
        const items = anyPictures(roll, 22), room = (): { area: typeof AREA; obstacles: ReturnType<typeof anyBox>[]; reserve: ReturnType<typeof anyBox> | null } => (
          { area: AREA, obstacles: some(roll, 1), reserve: reserveOf(roll) });
        return split.plan(roll.next() < 0.1 ? [null, ...items] : items, room(), room(), roll.pick([undefined, { maxSheets: 2 }, { minText: 12 }, { maxSheets: 4, minText: 10 }]));
      });
    });
    expect(new Set(seen.map(({ ok }) => ok)).size).toBe(2);
    expect(seen.some(({ sheets }) => sheets.length > 2)).toBe(true);
  });

  test('그림이 없으면 시트도 없다', async () => {
    const room = { area: AREA, obstacles: [], reserve: null };
    expect(await sameLayout(({ split }) => [split.plan(null, room, room), split.plan([], room, room)])).toHaveLength(2);
  });
});
