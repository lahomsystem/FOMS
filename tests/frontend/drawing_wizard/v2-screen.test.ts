/** 주 그림 크기 막대와 칸 머리 위 글자 지켜보기가 옛 스크립트와 같은지 본다. */

import { describe, expect, test, vi } from 'vitest';
import type { Sheet, SheetForm, SheetObject, TextObject } from '../../../frontend/drawing_wizard/core/types';
import type { HeroSize } from '../../../frontend/drawing_wizard/v2/types';
import { exact } from './mixed-values';
import { dice, picture } from './part-kit';
import { anySheet, fakeApi, sameV2, sheetWith, textOf, type Kit } from './v2-kit';

const count = <T>(howMany: number, make: (n: number) => T): T[] => Array.from({ length: howMany }, (_, n) => make(n));

describe('주 그림 크기 막대', () => {
  const sizes: (HeroSize | null)[] = [null, { min: 100, max: 180, pct: 140, manual: false }, { min: 100, max: 180, pct: 999, manual: true }, { min: 100, max: 180, pct: 20, manual: true }];
  /** 막대를 그리고 화면을 적은 다음, 있는 것을 모두 만져 본다. */
  const touch = (form: Partial<SheetForm>, size: HeroSize | null, more: { canSave?: boolean; noSheet?: boolean } = {}) => ({ size: kit }: Kit) => {
    const { api, log, now } = fakeApi(more.noSheet ? null : sheetWith([], form)), box = document.createElement('div');
    now.canSave = more.canSave ?? true;
    kit.render(box, size ? { size } : null, api, form.v2_style ?? 'hero');
    const first = [box.hidden, box.innerHTML], range = box.querySelector('input'), forms: string[] = [];
    const [low, high] = [range?.value, range?.disabled];
    ['100', '155', '155'].forEach((value) => {
      if (!range) return;
      range.value = value;
      ['input', 'change'].forEach((name) => { range.dispatchEvent(new Event(name)); });
      forms.push(box.querySelector('.dws-v2-size-val')!.textContent!, exact(now.sheet?.form));
    });
    box.querySelector('button')?.click();
    return { first, low, high, forms, last: exact(now.sheet?.form), log };
  };

  test('숨김 · 자동 · 직접 정함 · 고르게', async () => {
    for (const size of sizes) {
      for (const form of [{}, { v2_hero_size: '100' }, { v2_style: 'even', v2_hero_size: '100' }, { v2_style: 'even' }, { v2_hero_size: 'abc' }]) {
        for (const more of [{}, { canSave: false }, { noSheet: true }]) await sameV2(touch(form, size, more));
      }
    }
  });

  test('고르게에서 끌면 주 그림 크게로 바꾸고, 자동으로는 적은 값을 지운다', async () => {
    const even = await sameV2(touch({ v2_style: 'even', v2_hero_size: '100' }, sizes[2]!)), hero = await sameV2(touch({ v2_style: 'hero', v2_hero_size: '100' }, sizes[2]!));
    expect(even.forms[1]).toContain('hero');
    expect(even.log.slice(0, 3)).toEqual([['되돌리기 남김'], ['고침'], ['배치', 'size', {}]]);
    expect(hero.last).not.toContain('v2_hero_size');
    // 100 은 그대로라 넘어가고, 155 로 한 번 · 자동으로 한 번
    expect(hero.log).toHaveLength(6);
  });

  test('상자가 없으면 아무 일도 하지 않는다', async () => {
    expect(await sameV2(({ size }) => { const { api, log } = fakeApi(null); size.render(null, null, api, ''); return log; })).toEqual([]);
  });
});

describe('칸 머리 위 글자', () => {
  test('크기 지문 · 열 벌리기 · 고정', async () => {
    const seen = await sameV2(({ text, slots }) => {
      const roll = dice(81);
      return count(400, () => {
        const sheet = anySheet(roll), before = text.sig(sheet), ids = sheet.objects.filter(() => roll.next() < 0.3).map(({ id }) => id);
        const pinned = text.pin(sheet, ids), again = text.pin(sheet, ids);
        const spread = text.respace(sheet.objects.filter((o): o is TextObject => slots.role(o) === 'bom'));
        return { before, pinned, again, spread, sheet: exact(sheet) };
      });
    });
    expect(seen.some(({ pinned }) => pinned > 1) && seen.some(({ spread }) => spread > 1) && seen.every(({ again }) => again === 0)).toBe(true);
  });

  type Fake = ReturnType<typeof fakeApi>;
  type Step = (sheet: Sheet, fake: Fake) => void;
  const LAID = { v2_layout: 'band' };
  const sheetOf = (form: Partial<SheetForm> = LAID): Sheet => sheetWith([textOf('b-1', '[SR]', { x: 100, y: 60 }), textOf('b-2', '[EP]', { x: 170, y: 60 }), textOf('b-3', '[DOOR]', { x: 260, y: 60, locked: true }),
    textOf('n-1', '메모', { x: 500, y: 60 }), textOf('t', '그냥 글', { x: 700, y: 60 }), picture('a', { x: 300, y: 300 })], form);
  const wait = (ms: number): Step => () => { vi.advanceTimersByTime(ms); };
  const set = (change: Partial<Fake['now']>): Step => (_, { now }) => { Object.assign(now, change); };
  const write = (id: string, text: string): Step => (sheet) => { (sheet.objects.find((o) => o.id === id) as TextObject).text = text; };
  const drag = (id: string, x: number, y = 0): Step => (sheet, { tell }) => {
    const o = sheet.objects.find((one): one is Exclude<SheetObject, { points: number[] }> => one.id === id && 'x' in one)!;
    o.x += x;
    o.y += y;
    tell('moved', { ids: [id] });
  };
  const draw: Step = (_, { tell }) => { tell('render'); };
  const play = (steps: Step[], form?: Partial<SheetForm>) => sameV2(({ text }) => {
    vi.useFakeTimers();
    const sheet = sheetOf(form), fake = fakeApi(sheet), seen: unknown[] = [];
    text.init(fake.api);
    steps.forEach((step) => { step(sheet, fake); seen.push(fake.log.length); });
    return { seen, log: fake.log, sheet: exact(sheet), form: sheet.form, xs: sheet.objects.slice(0, 3).map((o) => (o as TextObject).x), wait: text.WAIT };
  });
  const LONG = '[SR]\n60*2440=2 길게 적은 글';
  const arrange = (reason: string): unknown[] => ['배치', reason, {}];

  test('글이 길어지면 마지막으로 고친 뒤 0.45초에 한 번만 다시 배치한다', async () => {
    const { seen, log } = await play([draw, write('b-1', LONG), draw, wait(300), write('b-1', `${LONG}\n더`), draw, wait(449), wait(1), draw, wait(900)]);
    expect([seen.slice(6, 8), log]).toEqual([[0, 1], [arrange('text')]]);
  });

  test('쓰는 중이거나 끄는 중이면 기다렸다가 한다', async () => {
    const { seen } = await play([draw, write('n-1', '두 줄로\n적은 메모'), draw, set({ editing: true }), wait(500), set({ editing: false, dragging: true }), wait(450), set({ dragging: false }), wait(450)]);
    expect([seen[6], seen[8]]).toEqual([0, 1]);
  });

  test('고정한 자재표가 넓어지면 그 자리에서 옆 열을 민다', async () => {
    const { log, xs } = await play([draw, write('b-1', LONG), draw, wait(450)], { ...LAID, v2_pin: 'b-1 b-2 b-3' });
    expect(log).toEqual([['고침'], ['다시 그림'], arrange('text')]);
    expect([xs[0], xs[1]! > 170, xs[2]]).toEqual([100, true, 260]);
  });

  test('배치하지 않는 때', async () => {
    const edit = [write('b-1', LONG), draw, wait(500)], off = { lowToUnsorted: true, photoFirst: true, sameScale: true, lockMoved: false };
    for (const steps of [[draw, wait(500)], [draw, set({ mode: 'free' }), ...edit, drag('b-1', 50)], [draw, set({ canSave: false }), ...edit, drag('b-1', 50)], [draw, write('t', '두 줄로\n적은 그냥 글'), draw, wait(500)],
      [draw, set({ sheet: null }), ...edit, drag('b-1', 50)], [draw, write('b-1', LONG), draw, set({ sheet: { ...sheetOf(), id: 's2' } }), wait(500)], [draw, set({ settings: off }), drag('b-1', 50)],
      [draw, drag('b-1', 6, -6)], [draw, drag('t', 90)], [draw, drag('a', 90)], [draw, (_, { tell }) => { tell('moved'); }]] as Step[][]) {
      expect((await play(steps)).log).toEqual([]);
    }
    expect((await play([draw, ...edit, drag('b-1', 50)], {})).log).toEqual([]);
  });

  test('기다리는 사이에 시트를 바꿔 그리면 새로 연 시트를 배치한다', async () => {
    const { log } = await play([draw, write('b-1', LONG), draw, set({ sheet: { ...sheetOf(), id: 's2' } }), draw, wait(450)]);
    expect(log).toEqual([arrange('text')]);
  });

  test('손으로 옮긴 글자를 고정한다', async () => {
    const note = await play([draw, drag('n-1', 0, 7)]), bom = await play([draw, drag('b-2', -40)]), twice = await play([draw, drag('n-1', 40), drag('n-1', 40)]);
    expect([note.form.v2_pin, note.log]).toEqual(['n-1', [arrange('pin')]]);
    expect([bom.form.v2_pin, bom.log]).toEqual(['b-2 b-1 b-3', [['고침'], ['다시 그림'], arrange('pin')]]);
    expect(twice.log).toEqual([arrange('pin'), arrange('pin')]);
    // 그리기 전에 옮긴 것은 견줄 자리가 없어 옮긴 것으로 본다
    expect((await play([drag('n-1', 0)])).form.v2_pin).toBe('n-1');
  });

  test('자재표를 고정했어도 설정이 꺼져 있으면 밀지 않는다', async () => {
    const off = { lowToUnsorted: true, photoFirst: true, sameScale: true, lockMoved: false };
    const { log } = await play([draw, set({ settings: off }), write('b-1', LONG), draw, wait(450)], { ...LAID, v2_pin: 'b-1' });
    expect(log).toEqual([arrange('text')]);
  });
});
