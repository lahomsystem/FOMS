/** 시트에 올린 것을 칸으로 묶는 일이 옛 스크립트와 같은지 본다. */

import { describe, expect, test } from 'vitest';
import type { PicSlot } from '../../../frontend/drawing_wizard/v2/types';
import { dice, LABELS, picture } from './part-kit';
import { anySettings, anySheet, sameV2, sheetWith, textOf } from './v2-kit';

const KEYS: PicSlot[] = ['photo', 'main', 'iso', 'detail', 'plan', 'unsorted'];

describe('칸으로 묶기', () => {
  test('묶음 · 고정 · 이름표 · 칸 이름 · 글자 딱지', async () => {
    const seen = await sameV2(({ slots }) => {
      const roll = dice(41);
      return Array.from({ length: 700 }, () => {
        const { objects, form } = anySheet(roll, 12), set = anySettings(roll), kitchen = roll.next() < 0.4;
        const g = slots.group(objects, { ...set, kitchen, guess: slots.parseGuess(form.v2_ai), pins: slots.parsePins(form.v2_pin) });
        return { g, titles: KEYS.map((key) => slots.title(key, g, kitchen)), boxes: KEYS.map((key) => slots.slotBox(g, key)),
          letters: [slots.letters(g, kitchen, true), slots.letters(g, kitchen, false)] };
      });
    });
    expect(seen.some(({ g }) => Object.keys(g.guess).length > 1)).toBe(true);
    expect(seen.some(({ g }) => Object.keys(g.pins).length > 1 && Object.keys(g.stay).length > Object.keys(g.pins).length)).toBe(true);
    expect(seen.some(({ letters: [laid] }) => laid!.detail === 'A')).toBe(true);
  });

  test('설정을 적지 않으면 켠 것으로 본다', async () => {
    const [bare, off] = await sameV2(({ slots }) => {
      const moved = picture('a', { x: 90, part: { label: '미분류', src: 'ai', ai: '부품 상세', arr: [0, 0, 100, 80] } });
      return [slots.group([moved], {}), slots.group([moved], { lowToUnsorted: false, lockMoved: false })];
    });
    expect([bare!.unsorted.length, bare!.fixed, off!.detail.length, off!.fixed]).toEqual([1, { a: true }, 1, {}]);
  });

  test('자재표 한 열만 고정해도 줄 전체를 둔다', async () => {
    const g = await sameV2(({ slots }) => slots.group([textOf('b-1', '[SR]'), textOf('b-2', '[EP]', { locked: true }), textOf('n-1', '메모')], { pins: { 'b-1': true } }));
    expect([g.stay, g.pins]).toEqual([{ 'b-1': true, 'b-2': true }, { 'b-1': true }]);
  });
});

describe('낱낱의 판정', () => {
  test('쓰임 · 글자 상자 · 옮겼나 · 고정인가 · 특이 사항 종류', async () => {
    const seen = await sameV2(({ slots }) => {
      const roll = dice(42);
      return Array.from({ length: 400 }, () => anySheet(roll).objects.map((o) => [slots.role(o), slots.isBom(o), slots.moved(o), slots.noteKind(o),
        slots.isFixed(o, {}), slots.isFixed(o, { lockMoved: false }), o.type === 'text' ? slots.textBox(o) : null])).flat();
    });
    expect(new Set(seen.map(([role]) => role))).toEqual(new Set(['image', 'bom', 'note', 'stamp', 'free']));
  });

  test('6px 까지 밀린 것은 옮긴 것이 아니다', async () => {
    const seen = await sameV2(({ slots }) => [[6, 0, 0, 0], [7, 0, 0, 0], [0, 7, 0, 0], [0, 0, 7, 0], [0, 0, 0, 7], [0, -7, 0, 0]].map(([x, y, w, h]) => (
      slots.moved(picture('a', { part: { label: '사진', src: 'ai', arr: [x!, y!, 100 + w!, 80 + h!] } })))));
    expect(seen).toEqual([false, true, true, true, true, true]);
  });

  test('이름표마다의 칸과 제품 이름마다의 종류', async () => {
    const kinds = await sameV2(({ slots }) => [
      LABELS.map((label) => [slots.slotOf(label, true), slots.slotOf(label, false)]), slots.KINDS, slots.FAM_OF, slots.MOVE_TOL,
      ['주방 냉장고장', '홈카페', '붙박이장', '', null, undefined].map((one) => slots.detectKind(one))]);
    expect(kinds[4]).toEqual(['fridge', 'kitchen', 'closet', 'closet', 'closet', 'closet']);
  });
});

describe('겹친 고정 풀기', () => {
  test('남길 것과 풀 것', async () => {
    const seen = await sameV2(({ slots }) => {
      const roll = dice(43);
      return Array.from({ length: 400 }, () => {
        const { objects } = anySheet(roll, 14), keep = roll.next() < 0.5 ? ['o-1', 'o-3'] : undefined, ids = slots.clashes(objects, anySettings(roll), keep);
        slots.release(objects, ids);
        return { ids, objects };
      });
    });
    expect(seen.some(({ ids }) => ids.length > 2)).toBe(true);
  });
});

describe('양식에 적는 글', () => {
  test('짐작과 고정을 풀고 다시 적기', async () => {
    const [guess, pins, long] = await sameV2(({ slots }) => {
      const { objects } = sheetWith([picture('a'), picture('b'), textOf('t', '글'), textOf('n-1', '메모')]);
      const many = Array.from({ length: 80 }, (_, n) => picture(`picture-${n}`)), texts = many.map(({ id }) => textOf(id, '글'));
      const read = slots.parseGuess('a=f68 b=d155 t=i9 c=x10 =f1 a=f1234 b');
      const all = Object.fromEntries(many.map(({ id }) => [id, { fam: 'i' as const, conf: 0.456 }]));
      return [[read, slots.formatGuess(read, objects), slots.formatGuess({ a: { fam: 'i', conf: 0 } }, objects), slots.parseGuess(undefined)],
        [slots.parsePins('t n-1  한글 a b=c'), slots.formatPins(slots.parsePins('t n-1 a'), objects), slots.parsePins(undefined)],
        [slots.formatGuess(all, many), slots.formatPins(slots.parsePins(many.map(({ id }) => id).join(' ')), texts)]];
    });
    expect([guess![1], pins![1]]).toEqual(['a=f68 b=d100', 't n-1']);
    expect(long!.every((text) => String(text).length > 480 && String(text).length <= 500)).toBe(true);
  });
});
