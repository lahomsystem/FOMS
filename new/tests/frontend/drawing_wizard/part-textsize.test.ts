/** 그림 속 글자 높이 재기 · 빈 시트 가리기 · 겹친 id 가르기가 옛 스크립트와 같은지 본다. */

import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { sameLayout } from './layout-kit';
import { dice, fakeCanvas, loadedPicture, type Dice } from './part-kit';

const INK = [[0, 0, 0, 255], [130, 130, 130, 255], [250, 86, 88, 255], [80, 112, 240, 255], [0, 0, 0, 200]];
const PAPER = [[255, 255, 255, 255], [150, 150, 150, 255], [0, 0, 0, 100], [255, 200, 0, 255]];

/** 숫자처럼 세로로 긴 덩어리와 선 · 얼룩이 섞인 점. */
function digits(roll: Dice, w: number, h: number, count: number): number[] {
  const dots = Array.from({ length: w * h }, () => roll.pick(PAPER)), high = 8 + roll.upTo(20);
  for (let n = 0; n < count; n += 1) {
    const x = n * 13 % w, y = roll.upTo(h - 10), bw = roll.pick([2, 5, 7, 8, 9, 40]), bh = roll.pick([high, high, high + 2, 3, 70]), ink = roll.pick(INK);
    for (let j = y; j < Math.min(h, y + bh); j += 1) for (let i = x; i < Math.min(w, x + bw); i += 1) if (roll.next() < 0.93) dots[j * w + i] = ink;
  }
  return dots.flat();
}

describe('글자 높이', () => {
  test('점에서 잰 높이', async () => {
    const seen = await sameLayout(({ textsize }) => {
      const roll = dice(41);
      return Array.from({ length: 120 }, () => {
        const w = 30 + roll.upTo(150), h = 30 + roll.upTo(100);
        return textsize.fromPixels(digits(roll, w, h, roll.upTo(18)), w, h, roll.pick([1, 0.8, 0.5, 0.31, 0, 2]));
      });
    });
    expect(seen.some((one) => one === 0) && new Set(seen).size > 10).toBe(true);
  });

  test('숫자로 보는 크기와 점 수의 끝', async () => {
    const seen = await sameLayout(({ textsize }) => [[3, 8, 0], [3, 7, 0], [45, 50, 0], [46, 50, 0], [20, 60, 0], [20, 61, 0], [20, 18, 0], [21, 18, 0], [3, 13, 1], [3, 12, 1]]
      .map(([w, h, thin]) => {
        const dots = Array.from({ length: 200 * 70 }, (_, at) => {
          const x = at % 200 % 60, y = Math.floor(at / 200), inside = x < w! && y < h! && (!thin || x === 1 || y === 0);
          return at % 200 < 180 && inside ? [0, 0, 0, 255] : [255, 255, 255, 255];
        });
        return textsize.fromPixels(dots.flat(), 200, 70, 1);
      }));
    expect(seen).toEqual([8, 0, 50, 0, 60, 0, 18, 0, 13, 0]);
  });

  test('점이 없거나 모자라면 모른다', async () => {
    expect(await sameLayout(({ textsize }) => [textsize.fromPixels(null, 4, 4, 1), textsize.fromPixels([], 0, 4, 1), textsize.fromPixels([1], 4, 4, 1),
      textsize.MAX_SIDE])).toEqual([0, 0, 0, 800]);
  });

  test('큰 그림은 줄여서 재고, 읽지 못하면 모른다', async () => {
    const [found] = await sameLayout(({ textsize }) => {
      const drawn = fakeCanvas(), broken = document.createElement('img');
      const digit = (w: number) => (at: number, color: number): number => (color < 3 && (at % w) % 12 < 5 && Math.floor(at / w) % 24 < 16 ? 0 : 255);
      Object.defineProperties(broken, { naturalWidth: { value: 30 }, naturalHeight: { value: 30 } });
      return [[loadedPicture(1600, 400, digit(800)), loadedPicture(120, 90, digit(120)), broken, loadedPicture(0, 0)].map(textsize.fromImage), drawn] as const;
    });
    expect(found).toEqual([32, 16, 0, 0]);
  });
});

describe('빈 시트', () => {
  const cases = JSON.parse(readFileSync('tests/fixtures/blank_sheet_cases.json', 'utf8')) as { name: string; sheet: { name?: string }; blank: boolean }[];

  test('서버와 함께 쓰는 사례대로 가린다', async () => {
    const sheets = cases.map(({ sheet }) => sheet);
    const [found] = await sameLayout(({ blank }) => [sheets.map(blank.isBlankSheet), blank.keep(sheets), blank.PRESET_TEXTS,
      blank.keep(null), [null, undefined, [], '글', 3, {}, { objects: '글' }, { objects: [null] }, { objects: ['글'] }].map(blank.isBlankSheet)] as const);
    expect(found).toEqual(cases.map(({ blank }) => blank));
  });

  test('빼놓은 시트를 알리는 글', async () => {
    const [few] = await sameLayout(({ blank }) => [[{ name: '1' }, {}], Array.from({ length: 6 }, (_, n) => ({ name: `시트 ${n}` })), [], null,
      [{ name: '그림', objects: [{ type: 'image' }] }]].map(blank.skipNote));
    expect(few).toBe('그림이 없는 시트 2장(1, 이름 없는 시트)은 보내지 않았어요');
  });
});

test('겹친 id 는 뒤의 것을 새로 짓고, 새 id 도 쓰인 것이면 다시 짓는다', async () => {
  const [sheets, count] = await sameLayout(({ ids }) => {
    const names = ['b', 'c', 'n1', 'n2'], made = [{ objects: [{ id: 'a' }, null, { id: 'b' }, { id: 'a' }] }, null, {}, { objects: null },
      { objects: [{}, { id: 'b' }, { id: 'c' }, { id: 'toString' }] }];
    const changed = ids.splitDupIds(made, () => names.shift()!);
    return [made, changed, ids.splitDupIds(null, () => ''), names] as const;
  });
  expect([JSON.stringify(sheets![0]), count]).toEqual(['{"objects":[{"id":"a"},null,{"id":"b"},{"id":"c"}]}', 3]);
});
