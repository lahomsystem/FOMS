/** 주 그림을 크게 놓는 셈이 옛 스크립트와 같은지 본다. 틀을 고르는 셈은 `v2-layout.test.ts` 가 함께 본다. */

import { describe, expect, test } from 'vitest';
import type { Group, Unit } from '../../../frontend/drawing_wizard/v2/types';
import { exact } from './mixed-values';
import { dice, type Dice } from './part-kit';
import { anyContext, anySheet, sameV2 } from './v2-kit';

const count = <T>(howMany: number, make: (n: number) => T): T[] => Array.from({ length: howMany }, (_, n) => make(n));
const unitOf = (id: string, nw: number, nh: number): Unit => ({ members: [{ id, nw, nh, tx: 20 }] });

/** 칸 한둘에 든 묶음들. 짝지은 그림과 넓이가 비슷한 것 · 두드러진 것이 섞인다. */
function anyGroups(roll: Dice): Group[] {
  let n = 0;
  return roll.pick([['main'], ['main', 'iso'], ['main', 'iso', 'detail'], []] as const).map((key) => ({ key, units: count(roll.upTo(4), () => ({
    members: count(roll.pick([1, 1, 2]), () => ({ id: `p${n += 1}`, nw: roll.pick([300, 600, 1500]), nh: roll.pick([200, 500, 900]), tx: 20 })) })) }));
}

describe('주 그림 키우기', () => {
  test('칸 모양 · 배율 · 지켜야 할 높이 · 막대로 정한 크기', async () => {
    const seen = await sameV2(({ hero }) => {
      const roll = dice(61);
      return count(700, () => {
        const minH = roll.next() < 0.3 ? { p1: roll.upTo(200), p2: roll.upTo(200) } : undefined;
        const options = { ...(minH ? { minH } : {}), free: roll.next() < 0.5, ratio: roll.pick([0, 0.2, 0.9]), goal: roll.pick([0, 0, 120, 400]) };
        return exact(hero.pack(anyGroups(roll), roll.pick([300, 700, 1300]), roll.pick([200, 450, 800]), roll.next() < 0.7, roll.next() < 0.2 ? undefined : options));
      });
    });
    expect(seen.filter((one) => one !== 'null').length).toBeGreaterThan(100);
  });

  test('두드러지지 않으면 키우지 않고, 제 칸에 다른 묶음이 있어도 키우지 않는다', async () => {
    const [similar, forced, crowded, value] = await sameV2(({ hero }) => {
      const near = [{ key: 'main' as const, units: [unitOf('a', 1000, 500), unitOf('b', 1000, 450)] }];
      const mixed = [{ key: 'main' as const, units: [unitOf('a', 1000, 900), unitOf('b', 100, 90)] }, { key: 'iso' as const, units: [unitOf('c', 100, 90)] }];
      return [hero.pack(near, 1300, 600, true), hero.pack(near, 1300, 600, true, { free: true }), hero.pack(mixed, 1300, 600, true), [hero.LEAD, hero.RATIO, hero.GAIN, hero.RMIN]] as const;
    });
    expect([similar, forced?.hero, crowded, value]).toEqual([null, ['a'], null, [1.3, 0.5, 1.15, 0.2]]);
  });

  test('시트마다 고른 틀 · 미리보기 · 막대의 범위', async () => {
    const seen = await sameV2(({ plan }) => {
      const roll = dice(62);
      return count(24, () => {
        const sheet = anySheet(roll, 6);
        sheet.objects.forEach((o) => { if (o.type === 'image') { delete o.locked; o.rotation = 0; } });
        const { out } = plan.build(sheet, anyContext(roll));
        return [out.band, out.column].map((one) => ({ hero: one?.hero, alt: one?.alt?.style, isManual: one?.size?.manual, all: one }));
      });
    });
    const all = seen.flat();
    expect(all.some(({ hero }) => hero) && all.some(({ alt }) => alt === 'hero') && all.some(({ alt }) => alt === 'even') && all.some(({ isManual }) => isManual)).toBe(true);
  });

  test('다른 틀이 점수가 높아도 글자가 안 읽히거나 사진과 작은 그림이 너무 줄면 고르지 않는다', async () => {
    await sameV2(({ plan }) => [13, 282, 317, 671].map((seed) => {
      const roll = dice(seed), sheet = anySheet(roll, 6);
      sheet.objects.forEach((o) => { if (o.type === 'image') { delete o.locked; o.rotation = 0; } });
      Object.assign(sheet.form, { v2_style: 'hero', v2_hero_size: '', v2_pick: '' });
      const { out } = plan.build(sheet, anyContext(roll));
      return [out.best, out.band, out.column];
    }));
  });
});
