/** 형광펜과 화이트의 고른 값 · 기록 · 그리기 · 도구 줄을 옛 `pen-white` 와 견준다. */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { Board, Box, InkObject, Point, Tool } from '../../../frontend/production_floor/pen/types';
import * as fresh from '../../../frontend/production_floor/pen/white';
import { blockStorage, oldPen } from './pen-old';

type White = typeof fresh;
const old = oldPen<White>('FomsPenWhite', 'pen-white');
const KEY = 'foms.production.pen.width.7';
const TOOLS: Tool[] = ['pen', 'marker', 'text', 'arrow', 'erase', 'white'];
const board = (more: Partial<Board> = {}): Board => ({ tool: 'pen', color: '#e11d48', width: 5, eraser: 'normal', ...more } as Board);
const rect = (more: Partial<Box> = {}): Box => ({ type: 'rect', x: 10, y: 20, w: 30, h: 40, fill: '#ffffff', ...more });

/** 옛것과 새것에 똑같이 시키고 답과 남은 저장소를 견준다. */
function both<T>(run: (white: White) => T, saved: Record<string, string> = {}): T {
  const ask = (white: White): { answer: T; saved: unknown } => {
    localStorage.clear();
    for (const [name, value] of Object.entries(saved)) localStorage.setItem(name, value);
    return { answer: run(white), saved: [localStorage.getItem(KEY), localStorage.length] };
  };
  const before = ask(old);
  const after = ask(fresh);
  expect(after).toEqual(before);
  return after.answer;
}

beforeEach(() => {
  localStorage.clear();
  document.body.innerHTML = '<div id="foms-sw-config" data-foms-subject="7"></div>';
});

describe('고른 색과 굵기', () => {
  it('색 · 흰색 · 굵기 범위가 같다', () => {
    expect([fresh.MARKERS, fresh.WHITE, fresh.RANGE]).toEqual([old.MARKERS, old.WHITE, old.RANGE]);
  });

  it.each([
    ['남긴 것이 없으면 기본 굵기로', {}],
    ['남긴 굵기로', { [KEY]: '{"pen":2.5,"marker":40,"white":60}' }],
    ['범위를 벗어난 굵기는 기본으로', { [KEY]: '{"pen":10,"marker":7,"white":"24"}' }],
    ['딱 떨어지지 않는 굵기는 기본으로', { [KEY]: '{"pen":2.513,"marker":8.05,"white":null}' }],
    ['깨진 글이면 기본으로', { [KEY]: '{깨짐' }],
    ['빈 값이면 기본으로', { [KEY]: 'null' }],
  ])('%s 연다', (_name, saved) => {
    both((white) => {
      const s = board();
      white.init(s);
      return s;
    }, saved);
  });

  it('남긴 굵기를 정말 읽는다', () => {
    localStorage.setItem(KEY, '{"pen":2.5,"marker":40,"white":60}');
    const s = board();
    fresh.init(s);
    expect([s.width, s.mwidth, s.wwidth]).toEqual([2.5, 40, 60]);
  });

  it('로그인한 사람을 모르면 0번 자리에 남긴다', () => {
    document.body.innerHTML = '';
    both((white) => { const s = board(); white.init(s); white.set(s, 'width', 3); });
    expect(localStorage.getItem('foms.production.pen.width.0')).toBe('{"pen":3}');
  });

  it('도구마다 값을 넣고 읽는 것이 같다', () => {
    const tries: [Parameters<White['set']>[1], string | number][] = [
      ['wmode', 'rect'], ['wmode', '모름'], ['color', '#22e06b'], ['color', '#e11d48'], ['width', 9], ['width', 24], ['width', 60], ['width', 61],
      ['width', 0], ['width', 8.03], ['width', NaN], ['width', '9'], ['tool', 'pen'], ['eraser', 'large']];
    for (const tool of TOOLS) {
      const answers = both((white) => {
        const s = board({ tool });
        white.init(s);
        return tries.map(([name, value]) => [
          white.set(s, name, value), { ...s }, white.get(s, 'color'), white.get(s, 'width'), white.get(s, 'tool'), white.get(s, 'wmode'), white.get(s, 'eraser')]);
      });
      expect(answers.some(([taken]) => taken)).toBe(true);
    }
  });

  it('저장소가 막혀 있어도 이번 판에서는 고른 굵기로 쓴다', () => {
    blockStorage();
    const widths = [old, fresh].map((white) => {
      const s = board({ tool: 'marker' });
      white.init(s);
      white.set(s, 'width', 30);
      return white.get(s, 'width');
    });
    vi.unstubAllGlobals();
    expect(widths).toEqual([30, 30]);
  });
});

describe('기록', () => {
  it('도구마다 새로 시작하는 기록이 같다', () => {
    for (const tool of TOOLS) for (const wmode of ['brush', 'rect'] as const) {
      both((white) => {
        const s = board({ tool });
        white.init(s);
        s.wmode = wmode;
        return [white.start(s, [12.3, 45.6]), white.box(s)];
      });
    }
    expect(fresh.start(board({ tool: 'white', wmode: 'rect' }), [1, 2])).toEqual({ type: 'rect', x: 1, y: 2, w: 0, h: 0, fill: '#ffffff' });
  });

  it('그릴 수 없는 네모와 너무 가는 네모를 똑같이 가린다', () => {
    const boxes = [rect(), rect({ w: 0 }), rect({ h: -1 }), rect({ x: NaN }), rect({ y: Infinity }), rect({ w: '30' as never }), rect({ h: undefined }),
      rect({ w: 3.9 }), rect({ h: 3.9 }), rect({ w: 4, h: 4 }), { type: 'pen', points: [], stroke: '', strokeWidth: 1 } as InkObject];
    expect(boxes.map(fresh.ok)).toEqual(boxes.map(old.ok));
    expect(boxes.map(fresh.small)).toEqual(boxes.map(old.small));
    expect(fresh.small(undefined)).toBe(old.small(undefined));
    expect(new Set(boxes.map(fresh.ok)).size).toBe(2);
  });

  it('끌면 네모와 그려 둔 그림이 함께 바뀐다', () => {
    const drags: [Point, Point][] = [[[10, 10], [50.26, 60.14]], [[50, 60], [10.04, 9.96]], [[5, 5], [5, 5]]];
    for (const [from, to] of drags) {
      const answer = both((white) => {
        const layer = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        const made = rect({ fill: '' });
        const node = white.svg(made, (tag, attributes) => {
          const shape = document.createElementNS('http://www.w3.org/2000/svg', tag);
          for (const [name, value] of Object.entries(attributes)) shape.setAttribute(name, String(value));
          return shape;
        });
        const first = node.outerHTML;
        layer.appendChild(node);
        white.drag(made, from, to, layer);
        white.drag(made, from, to, null);
        return [first, layer.innerHTML, made];
      });
      expect(answer[0]).not.toBe(answer[1]);
    }
  });

  it('저장할 그림에 같은 네모를 칠한다', () => {
    const painted = both((white) => {
      const calls: unknown[] = [];
      const canvas = { set fillStyle(color: string) { calls.push(color); }, fillRect: (...at: number[]) => { calls.push(at); } };
      white.fill2d(canvas as never, rect(), 1.5);
      white.fill2d(canvas as never, rect({ fill: '#000000' }), 1);
      return calls;
    });
    expect(painted).toEqual(['#ffffff', [15, 30, 45, 60], '#000000', [10, 20, 30, 40]]);
  });

  it('지우개가 네모에 닿는 자리가 같다', () => {
    const found = new Set<boolean>();
    for (let x = 0; x <= 50; x += 2.5) for (let y = 10; y <= 70; y += 2.5) for (const radius of [0, 5, 7.07]) {
      const now = fresh.hit(rect(), x, y, radius);
      expect(now).toBe(old.hit(rect(), x, y, radius));
      found.add(now);
    }
    expect(found.size).toBe(2);
  });
});

describe('도구 줄', () => {
  const BAR = `<div data-pp-colors><button data-pp-color="#e11d48"></button><button data-pp-color="#ffd400" hidden></button></div>
    <div data-pp-white-modes hidden><button data-pp-wmode="brush"></button><button data-pp-wmode="rect" aria-pressed="false"></button></div>
    <div data-pp-width-slider><input type="range" data-pp-width-range min="1" max="9" step="0.5"></div>`;

  it('도구와 화이트 꼴을 차례로 바꿔도 줄의 꼴이 같다', () => {
    const shown = both((white) => {
      const bar = document.createElement('div');
      bar.innerHTML = BAR;
      return TOOLS.flatMap((tool) => ['brush', 'rect'].map((mode) => { white.sync(bar, tool, mode); return bar.innerHTML; }));
    });
    expect(new Set(shown).size).toBeGreaterThan(3);
    both((white) => { const empty = document.createElement('div'); white.sync(empty, 'white', 'rect'); return empty.innerHTML; });
  });

  it('값이 같으면 화면을 건드리지 않는다', () => {
    const writes = both((white) => {
      const bar = document.createElement('div');
      bar.innerHTML = BAR;
      white.sync(bar, 'marker', 'brush');
      const spy = vi.spyOn(Element.prototype, 'setAttribute');
      white.sync(bar, 'marker', 'brush');
      const names = spy.mock.calls.map(([name]) => name).filter((name) => name !== 'hidden');
      spy.mockRestore();
      return names;
    });
    expect(writes).toEqual([]);
  });
});
