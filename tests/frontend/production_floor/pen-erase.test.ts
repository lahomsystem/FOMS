/** 지우개의 크기 · 닿은 기록 가리기 · 도구 줄 · 굵기 점을 옛 `pen-erase` 와 견준다. */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as fresh from '../../../frontend/production_floor/pen/erase';
import type { Ink, InkObject, Tool } from '../../../frontend/production_floor/pen/types';
import { blockStorage, dice, oldPen } from './pen-old';

type Eraser = typeof fresh;
const KEY = 'foms.production.pen.eraser';
// 옛 지우개는 부를 때마다 창에서 화이트를 찾으므로, 옛것을 부르는 동안에만 걸어 둔다.
const oldWhite = oldPen<object>('FomsPenWhite', 'pen-white');
const old = oldPen<Eraser>('FomsPenErase', 'pen-erase');

function both<T>(run: (eraser: Eraser) => T): T {
  Object.assign(window, { FomsPenWhite: oldWhite });
  const before = run(old);
  Reflect.deleteProperty(window, 'FomsPenWhite');
  const after = run(fresh);
  expect(after).toEqual(before);
  return after;
}

beforeEach(() => { localStorage.clear(); });

describe('지우개 크기', () => {
  it('고른 크기를 남기고 다시 읽는다', () => {
    expect(fresh.SIZES).toEqual(old.SIZES);
    const names = ['small', 'normal', 'large', 'toString', '', 3, null];
    expect(both((eraser) => names.map(eraser.has))).toEqual([true, true, true, false, false, false, false]);
    expect(both((eraser) => names.map((name) => { eraser.save(String(name)); return [localStorage.getItem(KEY), eraser.load()]; }))[2]).toEqual(['large', 'large']);
    expect(both((eraser) => { localStorage.clear(); return eraser.load(); })).toBe('normal');
  });

  it('저장소가 막혀 있으면 보통 크기다', () => {
    blockStorage();
    const loaded = both((eraser) => { eraser.save('large'); return eraser.load(); });
    vi.unstubAllGlobals();
    expect(loaded).toBe('normal');
  });
});

describe('닿은 기록', () => {
  const objects: InkObject[] = [
    { type: 'pen', points: [100, 100, 200, 100, 200, 200], stroke: '#111', strokeWidth: 5 },
    { type: 'pen', points: [300, 300], stroke: '#111', strokeWidth: 9 },
    { type: 'pen', points: [], stroke: '#111', strokeWidth: 9 },
    { type: 'pen', points: [150, 150, 150, 150], stroke: '#ffd400', strokeWidth: 40, opacity: 0.4 },
    { type: 'arrow', points: [50, 350, 350, 50], stroke: '#111', strokeWidth: 0 },
    { type: 'text', x: 220, y: 260, text: '상판 A3', fill: '#111', fontSize: 30 },
    { type: 'text', x: 20, y: 60, text: 'up', fill: '#111', fontSize: 0 },
    { type: 'rect', x: 240, y: 60, w: 60, h: 50, fill: '#ffffff' },
  ];

  it('도면 곳곳을 세 크기로 문질러도 같은 기록에 닿는다', () => {
    const seen = new Set<number>();
    for (let x = 0; x <= 400; x += 8) for (let y = 0; y <= 400; y += 8) for (const size of ['small', 'normal', 'large', '모름']) {
      const found = both((eraser) => eraser.at(objects, x, y, size, 0.7));
      found.forEach((index) => seen.add(index));
      expect(found).toEqual([...found].sort((a, b) => b - a));
    }
    expect([...seen].sort()).toEqual([0, 1, 3, 4, 5, 6, 7]);
  });

  it('아무렇게나 그은 긴 선도 같다', () => {
    const roll = dice(11);
    const lines = Array.from({ length: 12 }, (): InkObject => (
      { type: 'pen', points: Array.from({ length: 2 + roll(40) }, () => roll(4000) / 10), stroke: '#111', strokeWidth: roll(20) }));
    let touched = 0;
    for (let turn = 0; turn < 400; turn += 1) {
      const [x, y, radius] = [roll(4000) / 10, roll(4000) / 10, roll(200) / 10];
      touched += both((eraser) => eraser.hits(lines, x, y, radius)).length;
    }
    expect(touched).toBeGreaterThan(100);
  });
});

describe('도구 줄', () => {
  const BAR = `<div data-pp-widths class="is-off box"><div data-pp-width-slider><input type="range" min="0" max="60" step="0.5" value="1" data-pp-width-range>
    <svg><circle data-pp-width-dot r="1"></circle></svg></div></div><div data-pp-eraser-sizes hidden>
    <button data-pp-eraser="small"></button><button data-pp-eraser="large"></button></div><div data-pp-white-modes></div>`;
  const TOOLS: Tool[] = ['pen', 'erase', 'marker', 'white', 'text'];

  it('도구를 바꿀 때마다 줄의 꼴이 같다', () => {
    const shown = both((eraser) => {
      const bar = document.createElement('div');
      bar.innerHTML = BAR;
      return TOOLS.flatMap((tool) => ['small', 'normal', 'large'].map((size) => { eraser.sync(bar, tool, size, 'rect'); return bar.innerHTML; }));
    });
    expect(new Set(shown).size).toBeGreaterThan(5);
    both((eraser) => { const empty = document.createElement('div'); eraser.sync(empty, 'pen', 'small', 'brush'); return empty.innerHTML; });
  });

  it('굵기 점은 지금 화면에서 그어질 굵기만 하다', () => {
    const ink = (width: number, shown: number | null): Ink => ({
      get: () => width, base: () => ({ w: 1478, h: 1000 }),
      native: () => ({ s: { svg: shown === null ? null : { getBoundingClientRect: () => ({ width: shown }) } } }),
    }) as unknown as Ink;
    const dots = both((eraser) => {
      const bar = document.createElement('div');
      bar.innerHTML = BAR;
      return [[5, 739], [5, 739], [40, 2956], [1, 100], [7, 0], [7, null], [0.5, 1500]].map(([width, shown]) => {
        eraser.width(bar, ink(width as number, shown as number | null));
        return [bar.querySelector('input')?.value, bar.querySelector('circle')?.getAttribute('r')];
      });
    });
    expect(dots.slice(0, 4)).toEqual([['5', '1.25'], ['5', '1.25'], ['40', '12'], ['1', '0.5']]);
    both((eraser) => { eraser.width(document.createElement('div'), ink(5, 700)); });
  });
});
