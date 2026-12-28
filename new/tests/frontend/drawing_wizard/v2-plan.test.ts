/** 시트의 배치 계획 · 시트에 붙이기 · 나누기가 옛 스크립트와 같은지 본다. 붙인 시트는 저장되므로 칸의 차례까지 견준다. */

import { describe, expect, test } from 'vitest';
import type { Sheet, SheetObject } from '../../../frontend/drawing_wizard/core/types';
import type { Template, V2Settings } from '../../../frontend/drawing_wizard/v2/types';
import { exact } from './mixed-values';
import { dice, picture } from './part-kit';
import { anyContext, anySheet, sameV2, SETTINGS, sheetWith, textOf } from './v2-kit';

const count = <T>(howMany: number, make: () => T): T[] => Array.from({ length: howMany }, make);
const box = (id: string, more: object): SheetObject => ({ id, type: 'rect', x: 0, y: 0, w: 40, h: 20, rotation: 0, stroke: '#000000', strokeWidth: 1, ...more } as SheetObject);
const placed = (id: string, x: number, y: number, more: Partial<ReturnType<typeof picture>> = {}): ReturnType<typeof picture> => (
  picture(id, { x, y, w: 200, h: 100, part: { label: '정면·내부', src: 'ai', arr: [x, y, 200, 100] }, ...more }));

describe('배치 계획', () => {
  test.each([71, 72, 73])('계획 · 바뀌는 것 · 붙인 시트 · 비율 · 나눌 묶음 (%i)', async (seed) => {
    const seen = await sameV2(({ plan }) => {
      const roll = dice(seed);
      return count(30, () => {
        const sheet = anySheet(roll), context = anyContext(roll), before = exact(sheet), made = plan.build(sheet, context), again = plan.build(sheet, context);
        const untouched = exact(sheet) === before, pct = plan.nowPct(made, sheet), key = made.out.best, res = key ? made.out[key] : null;
        const told = { pct, after: plan.afterPct(made, pct), split: plan.splitGroups(made), untouched, remembered: again.out === made.out };
        if (!res || !key) return { made, told, applied: '', diff: null, still: null };
        const diff = plan.diff(sheet, res, key), n = plan.apply(sheet, res, { template: key });
        return { made, told: { ...told, n }, applied: exact(sheet), diff, still: plan.diff(sheet, res, undefined) };
      });
    });
    expect(seen.every(({ told }) => told.untouched && told.remembered)).toBe(true);
    expect(seen.some(({ made }) => made.stay > 0 && made.input.obstacles.length > made.stay)).toBe(true);
    expect(seen.some(({ told }) => told.split) && seen.some(({ told }) => !told.split)).toBe(true);
    expect(seen.every(({ still }) => !still || (still.n === 0 && !still.any))).toBe(true);
  });

  test('그림이 없는 시트는 마법사에 묻지 않는다', async () => {
    const [made, asked] = await sameV2(({ plan }) => {
      const log: string[] = [];
      const items = (): [] => { log.push('그림'); return []; }, baseline = (): object => { log.push('기준'); return {}; };
      return [plan.build(sheetWith([textOf('b-1', '[SR]')]), { items, baseline: baseline as () => Record<string, never>, productText: '', settings: SETTINGS }), log] as const;
    });
    expect([made.out.best, asked]).toEqual(['band', []]);
  });

  test('설정을 적지 않으면 켠 것으로 보고, 계획이 없으면 비율을 비워 둔다', async () => {
    const [made, , after] = await sameV2(({ plan }) => {
      const set = (settings: object) => plan.build(sheetWith([]), { items: () => [], baseline: () => ({}), productText: '', settings: settings as V2Settings }).settings;
      return [set({}), set({ lowToUnsorted: false, photoFirst: false, sameScale: false, lockMoved: false }), plan.afterPct(null, {})];
    });
    expect([made, after]).toEqual([SETTINGS, null]);
  });
});

describe('바뀌는 것', () => {
  test('자리는 그대로이고 크기만 다른 그림도 센다', async () => {
    const res = { template: 'band' as Template, slots: [], moves: [{ id: 'a', x: 100, y: 100, w: 200, h: 90 }, { id: 'b-1', x: 0, y: 0, w: 999, h: 999 }] };
    const seen = await sameV2(({ plan }) => ['band', 'column'].map((now) => [100, 90].map((h) => (
      plan.diff(sheetWith([placed('a', 100, 100, { h }), textOf('b-1', '[SR]')], { v2_layout: now }), res, undefined)))));
    expect(seen).toEqual([[{ n: 1, any: true }, { n: 0, any: false }], [{ n: 1, any: true }, { n: 0, any: true }]]);
  });
});

describe('감싸는 상자', () => {
  test('돌린 그림 · 타원 · 점이 홀수인 획', async () => {
    const seen = await sameV2(({ plan }) => {
      const roll = dice(75);
      return [...count(300, () => anySheet(roll).objects).flat().map((o) => plan.stayBox(o)), plan.stayBox({ id: 'p', type: 'pen', rotation: 0, stroke: '', strokeWidth: 1, points: [5, 9, 3] })];
    });
    expect(seen[seen.length - 1]).toEqual({ x: 5, y: 9, w: 0, h: 0 });
  });
});

describe('붙이기', () => {
  const to = { template: 'band' as Template, slots: [], moves: [{ id: 'a', x: 500, y: 300, w: 400, h: 300 }, { id: 'small', x: 0, y: 0, w: 50, h: 50 }, { id: 'n-1', x: 7, y: 8, w: 99, h: 99 }, { id: '없는 것', x: 1, y: 1, w: 1, h: 1 }] };
  const applied = (objects: SheetObject[]) => sameV2(({ plan }) => {
    const sheet = structuredClone<Sheet>(sheetWith(objects));
    return [plan.apply(sheet, to), exact(sheet), sheet] as const;
  });

  test('제자리에 있던 그림만 그 안의 메모를 데려간다', async () => {
    const [n, , sheet] = await applied([placed('a', 100, 100), textOf('t', '치수', { x: 150, y: 120, w: 40, size: 16 }), box('r', { x: 180, y: 150 }), box('zero', { x: 150, y: 150, w: 0 }),
      box('pinned', { x: 150, y: 150, locked: true }), box('far', { x: 900, y: 700 }), textOf('n-1', '특이', { x: 150, y: 120 }),
      { id: 'pen', type: 'pen', rotation: 0, stroke: '', strokeWidth: 1, points: [110, 110, 200, 180] }]);
    const at = Object.fromEntries(sheet.objects.map((o) => [o.id, o]));
    expect(n).toBe(6);
    expect([at.t, at.r, at.zero, at.pinned, at.far, at['n-1']]).toMatchObject([{ x: 600, y: 360, w: 40 }, { x: 660, y: 450, w: 80, h: 60 }, { x: 600, y: 450, w: 0, h: 20 }, { x: 150 }, { x: 900 }, { x: 7, y: 8, w: 60 }]);
    expect(at.pen!.points).toEqual([520, 330, 700, 540]);
    expect(at.a).toMatchObject({ x: 500, w: 400, part: { arr: [500, 300, 400, 300] } });
  });

  test('손댄 그림 · 잠근 그림 · 새로 올린 그림은 메모를 두고 간다', async () => {
    const memo = box('r', { x: 150, y: 140 });
    for (const a of [placed('a', 100, 100, { x: 90 }), placed('a', 100, 100, { locked: true }), placed('a', 100, 100, { part: { label: '사진', src: 'ai' } }), placed('a', 100, 100, { part: undefined })]) {
      const [n, , sheet] = await applied([a, memo]);
      expect([n, sheet.objects[1]]).toMatchObject([1, { x: 150, y: 140 }]);
    }
  });

  test('겹친 그림 안의 메모는 작은 그림을 따라간다', async () => {
    const [, , sheet] = await applied([placed('small', 120, 110, { w: 100, h: 50, part: { label: '사진', src: 'ai', arr: [120, 110, 100, 50] } }), placed('a', 100, 100), box('r', { x: 130, y: 120, w: 10, h: 10 })]);
    expect(sheet.objects[2]).toMatchObject({ x: 5, y: 10 });
  });
});
