/** 자동 배치를 시트에 붙이는 셈과 묻는 창이 옛 스크립트와 같은지 본다. */

import { describe, expect, test } from 'vitest';
import type { SheetObject, TextObject } from '../../../frontend/drawing_wizard/core/types';
import type { UploadSeq } from '../../../frontend/drawing_wizard/part/arrange';
import type { KindCounts, SplitPlan } from '../../../frontend/drawing_wizard/part/split';
import { AREA, anyBox, sameLayout } from './layout-kit';
import { anyPart, dice, picture, type Dice } from './part-kit';

const words = (id: string, text = '글'): TextObject => (
  { id, type: 'text', x: 1, y: 2, w: 3, rotation: 0, text, size: 20, color: '#000000', bold: false, align: 'left' });

function anyObjects(roll: Dice): SheetObject[] {
  return Array.from({ length: roll.upTo(9) }, (_, n) => {
    if (roll.next() < 0.4) return words(`t${n}`);
    const one = picture(`p${n}`, { ...anyBox(roll), rotation: roll.pick([0, 0, 90]) });
    if (roll.next() < 0.2) one.flipX = true;
    if (roll.next() < 0.2) one.flipY = true;
    if (roll.next() < 0.2) one.locked = true;
    const part = anyPart(roll);
    return part ? { ...one, part } : one;
  });
}

const shuffled = <T>(roll: Dice, list: T[]): T[] => list.map((one) => [roll.next(), one] as const).sort(([a], [b]) => a - b).map(([, one]) => one);

describe('시트에 붙이는 셈', () => {
  test('자재표 글인지와 비워 둘 자리', async () => {
    const [found] = await sameLayout(({ arrange }) => {
      const roll = dice(31);
      const texts = ['[SR]\n', '  [EP] 18', '[열두 글자까지 되는말]', '[열세 글자부터는 아니에요]', '[]', '글 [SR]', '', null, undefined];
      const zones = Array.from({ length: 200 }, () => arrange.bomZone(
        Array.from({ length: roll.upTo(6) }, () => ({ ...anyBox(roll), line: roll.pick([0, 25, 40]) })), roll.pick([AREA, { x0: 0, y0: 0, x1: 500, y1: 400 }])));
      return [texts.map(arrange.isBomText), zones] as const;
    });
    expect(found).toEqual([true, true, true, false, false, false, false, false, false]);
  });

  test('같이 올린 그림은 고른 순서대로 놓는다', async () => {
    const [plain] = await sameLayout(({ arrange }) => {
      const roll = dice(32), three = [{ id: 'a' }, { id: 'b' }, { id: 'c' }];
      return [arrange.order(three, { a: [1, 2], c: [1, 0] }), ...Array.from({ length: 200 }, () => {
        const images = Array.from({ length: roll.upTo(10) }, (_, n) => ({ id: `p${n}` })), seq: UploadSeq = {};
        images.forEach(({ id }) => { if (roll.next() < 0.7) seq[id] = [roll.upTo(3), roll.upTo(5)]; });
        return arrange.order(images, seq);
      })];
    });
    expect(plain).toEqual({ a: 2, b: 1, c: 0 });
  });

  test('그림 자리 지문과 겹친 차례', async () => {
    const [lifted] = await sameLayout(({ arrange }) => {
      const roll = dice(33);
      const first = arrange.reorder([picture('a'), words('글'), picture('b')], ['b', 'a']).map(({ id }) => id);
      return [first, arrange.signature(null), ...Array.from({ length: 200 }, () => {
        const objects = anyObjects(roll), placed = shuffled(roll, objects.filter(({ type }) => type === 'image')).slice(0, roll.upTo(8));
        return [arrange.signature(objects), arrange.reorder(objects, [...placed.map(({ id }) => id), '없는 그림'])];
      })];
    });
    expect(lifted).toEqual(['b', 'a', '글']);
  });

  test('새 시트 자리표가 차지할 자리', async () => {
    await sameLayout(({ arrange }) => [0, 14, 20, 33].map((size) => arrange.seedRects(
      [{ x: 10, y: 20, text: '[SR]\n' }, { x: 90, y: 20, text: '[마이다]\n둘째 줄' }, { x: 5, y: 6 }], size)));
  });
});

describe('창과 알림 글', () => {
  const none: KindCounts = { n: 0, front: 0, iso: 0, other: 0, plan: 0, small: 0, photo: 0 };
  const splitOf = (ok: boolean, sheets: number): SplitPlan => ({ ok, sheets: Array.from({ length: sheets }, () => ['a']),
    counts: Array.from({ length: sheets }, (_, n) => ({ ...none, n: 5 + n, front: 1, iso: n, photo: 2, small: n % 2 })) });

  test('너무 작을 때 묻는 글', async () => {
    const seen = await sameLayout(({ arrange }) => [null, 0.4, 7.9].flatMap((minText) => [null, splitOf(true, 1), splitOf(true, 2), splitOf(false, 4)]
      .flatMap((split) => [0, 2, 9].flatMap((room) => [0, 3].flatMap((skipped) => [undefined, null, 0.2, 88.7].flatMap((photo) => [{}, { min: 11, photoMin: 90 }]
        .map((more) => arrange.crowdedLines(minText, split, { room, skipped, photo, ...more }))))))));
    expect(seen.flat().every((line) => !/undefined|NaN|null/.test(line))).toBe(true);
  });

  test('놓은 뒤의 알림', async () => {
    const [notes] = await sameLayout(({ arrange }) => [
      [arrange.skippedNote(2, 1), arrange.guessNote(['정면·도어', '정면·도어'])],
      [arrange.skippedNote(0, 3), arrange.skippedNote(4, 0), arrange.kindsText({ front: 1, iso: 5, n: 6 }), arrange.kindsText({})],
      ([[], ['모르는 이름'], ['정면·내부'], ['입체·내부', '입체·도어'], ['입체·도어']]).map(arrange.guessNote),
      [false, true].flatMap((crowded) => (['', 'text', 'photo', undefined] as const).flatMap((why) => [null, 0.3, 7.6].flatMap((minText) => [null, 77]
        .map((photo) => arrange.keptText({ crowded, why, minText, photo }))))),
    ]);
    expect(notes).toEqual([' · 돌리거나 잠근 그림 2장은 그대로 두었어요 — 테두리 밖 1장을 골라 두었어요',
      ' · 크기가 같아 도어 자리에 놓은 그림 2장 — 맞으면 골라서 숫자키 2']);
  });
});

describe('묻는 창', () => {
  const question = (primary = true) => ({ title: '그림이 많아요', lines: ['첫째 <b>줄</b>', '둘째 줄', '셋째 줄'],
    buttons: [{ id: null, label: '나중에' }, { id: 'keep' as const, label: '그래도' }, { id: 'split' as const, label: '나누기', primary }] });

  test('모양 · 초점 · 고른 것', async () => {
    const seen = await sameLayout(async ({ arrange }) => {
      const root = document.createElement('div'), found: unknown[] = [];
      root.id = 'dws-root';
      for (const [primary, label] of [[true, '나누기'], [false, '그래도'], [true, '나중에']] as const) {
        document.body.append(...(primary ? [root] : []));
        const answer = arrange.ask(question(primary));
        found.push(document.body.innerHTML, document.activeElement?.textContent);
        [...document.querySelectorAll('button')].filter((one) => one.textContent === label).forEach((one) => { one.click(); one.click(); });
        found.push(await answer, document.body.innerHTML);
        root.remove();
      }
      return found;
    });
    expect([seen[1], seen[2], seen[6], seen[10]]).toEqual(['나누기', 'split', 'keep', null]);
  });

  test('닫으면 null 이고, 떠 있는 동안 단축키가 뒤로 가지 않는다', async () => {
    const [answer, keys] = await sameLayout(async ({ arrange }) => {
      let heard = 0;
      const listen = (): void => { heard += 1; };
      document.addEventListener('keydown', listen);
      const asked = arrange.ask(question()), dialog = document.querySelector('dialog')!;
      dialog.querySelector('button')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'z', ctrlKey: true, bubbles: true }));
      const cancel = new Event('cancel', { cancelable: true });
      dialog.dispatchEvent(cancel);
      return [await asked, heard, cancel.defaultPrevented, document.querySelector('dialog')];
    });
    expect([answer, keys]).toEqual([null, 0]);
  });

  test('창을 여닫는 일이 막혀도 묻고 답한다', async () => {
    const seen = await sameLayout(async ({ arrange }) => {
      const found: unknown[] = [];
      for (const broken of [true, false]) {
        const calls: string[] = [], proto = HTMLDialogElement.prototype;
        const act = (name: string) => function (): void { calls.push(name); if (broken) throw new Error('막힘'); };
        Object.defineProperty(proto, 'showModal', { configurable: true, value: act('연다') });
        Object.defineProperty(proto, 'close', { configurable: true, value: act('닫는다') });
        const asked = arrange.ask(question()), open = document.querySelector('dialog')!.hasAttribute('open');
        document.querySelector('button')!.click();
        found.push([open, await asked, calls]);
        Reflect.deleteProperty(proto, 'showModal');
        Reflect.deleteProperty(proto, 'close');
      }
      return found;
    });
    expect(seen).toEqual([[true, 'split', ['연다', '닫는다']], [false, 'split', ['연다', '닫는다']]]);
  });
});
