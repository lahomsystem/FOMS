/** 돋보기 칸에 크게 쓰는 일을 옛 `pen-mag` · `pen-mag-fwd` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { type Seen, type Step, click, ok, refuse, together, type, wait } from './home-screen';
import { act, asked, empty, memos, noteStep, noted, onBoard, onPad, setBox, shown, stroke, tool, writing } from './pen-page';
import { send } from './touch-scene';

interface Mag { view: () => object | null; width: (chosen: number) => number; feed: (type: string, init: object) => void }
const mag = (): Mag => asked('FomsPenMag');
const toggle = click('[data-pp-mag-toggle]');
const next = click('[data-pp-mag-next]');
const line = click('[data-pp-mag-line]');
const times = (many: number): Step => click(`[data-pp-mag-zoom="${many}"]`);
const view = (): string => shown('[data-pp-mag-svg]').getAttribute('viewBox') ?? '';
const seeing = noteStep(view);
const drawn = (): Element[] => Array.from(document.querySelectorAll('[data-pp-ink] [data-pp-o]'));
const widths = (): unknown[] => Array.from(document.querySelectorAll('[data-pp-ink] [data-pp-o] path:nth-child(2)'), (path) => path.getAttribute('stroke-width'));
const padStroke = stroke(onPad, [750, 150], [800, 200], [900, 180]);
const field = '[data-pp-ptext]';
/** 저장할 때 보내는 기록. */
const sent = (seen: Seen): { type: string; points: number[]; strokeWidth: number }[] => {
  const [, [text]] = seen.log.find(([kind]) => kind === 'Blob') as [string, string[]];
  return (JSON.parse(text as string) as { objects: { type: string; points: number[]; strokeWidth: number }[] }).objects;
};
const saved = ok({ note: { id: 9, version: 1 } });

describe('돋보기를 켜고 끈다', () => {
  it('켜면 지금 보이는 자리를 세 배로 보이고, 끄면 틀과 칸을 치운다', async () => {
    const seen = await writing([toggle, seeing, toggle, setBox('stage', 200, 100, 600, 500), toggle, seeing], { answers: [noted()] });
    expect(memos(seen)).toEqual([expect.stringMatching(/^0 0 \d/), expect.stringMatching(/^0 0 \d/)]);
    expect(shown('[data-pp-viewer]').classList.contains('is-mag')).toBe(true);
    expect([document.querySelectorAll('.pp-mag-frame').length, shown('[data-pp-mag-svg] g').children.length]).toEqual([1, 1]);
    expect(shown('[data-pp-mag-svg] image').getAttribute('href')).toBeTruthy();
  });

  it('도면을 키워 보던 자리에서 시작한다', async () => {
    const seen = await writing([setBox('stage', 400, 200, 400, 300), toggle, seeing], { answers: [noted()] });
    expect(memos(seen)[0]).toMatch(/^600 280 /);
    await writing([setBox('board', 0, 0, 0, 0), toggle]);
    expect(view()).toMatch(/^0 0 /);
  });

  it('기록을 받기 전이나 버릴지 묻는 동안에는 켜지지 않는다', async () => {
    await writing([toggle], { answers: ['cut'] });
    expect(shown('[data-pp-mag]').hidden).toBe(true);
    const seen = await writing([toggle, ...padStroke, act('cancel'), wait(20), next, ...padStroke, onPad('down', 760, 160), seeing, toggle, toggle, act('keep'), wait(20), toggle, next, seeing]);
    expect(drawn()).toHaveLength(1);
    expect(memos(seen)[0]).not.toBe(memos(seen)[1]);
  });

  it('배율을 고르고, 다음 칸과 줄 바꿈으로 옮긴다', async () => {
    const seen = await writing([toggle, times(2), seeing, times(4), seeing, next, seeing, next, line, seeing, ...Array.from({ length: 14 }, () => next), seeing, ...Array.from({ length: 14 }, () => line), seeing]);
    const places = memos(seen).map((text) => String(text).split(' ').map(Number));
    expect(places[0]?.[2]).toBeCloseTo((places[1]?.[2] ?? 0) * 2, 0);
    expect(places[2]?.[0]).toBeCloseTo((places[1]?.[2] ?? 0) * 0.8, 0);
    expect([places[3]?.[0], (places[3]?.[1] ?? 0) > 0]).toEqual([0, true]);
    expect((places[4]?.[0] ?? 0) + (places[4]?.[2] ?? 0)).toBeCloseTo(1478, 0);
    expect((places[5]?.[1] ?? 0) + (places[5]?.[3] ?? 0)).toBeCloseTo(1000, 0);
  });

  it('창 크기나 확대가 바뀌면 다음 프레임에 따라가고, 저장하는 동안 단추를 잠근다', async () => {
    const locked = noteStep(() => (shown('[data-pp-mag-next]') as HTMLButtonElement).disabled);
    const seen = await writing([
      toggle, wait(20), seeing, setBox('pad', 700, 100, 300, 300), wait(20), seeing,
      () => { shown('[data-pp-ink]').style.transform = 'scale(3)'; }, wait(20), noteStep(() => shown('.pp-mag-over').style.transform),
      setBox('viewer', 0, 0, 0, 0), wait(20), seeing, setBox('viewer', 0, 0, 1280, 800),
      ...padStroke, together(act('save'), () => vi.advanceTimersByTime(20), locked), wait(20), locked, toggle, wait(40), toggle, wait(20),
    ], { answers: [empty, refuse()] });
    const [first, second, transform, third, ...rest] = memos(seen);
    expect(first).not.toBe(second);
    expect([transform, third]).toEqual(['scale(3)', second]);
    expect(rest).toEqual([true, false]);
  });

  it('켠 채로 저장하거나 버려도 다음에는 꺼진 채로 연다', async () => {
    const again = click('[data-pp-pen-open]');
    const off = noteStep(() => [shown('[data-pp-mag]').hidden, shown('[data-pp-viewer]').className, shown('[data-pp-mag-svg]').childElementCount, mag().view(), mag().width(5)]);
    const seen = await writing([toggle, ...padStroke, act('save'), off, again, toggle, ...padStroke, act('cancel'), act('drop'), off, again, off, toggle, times(2), seeing], { answers: [empty, saved, empty, empty] });
    const closed = [true, expect.not.stringContaining('is-mag'), 0, null, 5];
    expect(memos(seen).slice(0, 2)).toEqual([closed, closed]);
  });

  it('돋보기 칸이 없는 창에서는 붙지 않는다', async () => {
    const seen = await writing([toggle, ...stroke(onBoard, [200, 100], [300, 200]), noteStep(() => mag().view())], { more: () => shown('[data-pp-mag]').remove() });
    expect([memos(seen), drawn().length]).toEqual([[null], 1]);
  });
});

describe('칸에 쓴다', () => {
  it('크게 쓴 선이 도면에 작고 가늘게 남는다', async () => {
    const seen = await writing([toggle, ...padStroke, times(2), ...padStroke, times(4), ...padStroke, act('save')], { answers: [empty, saved] });
    expect(sent(seen).map(({ strokeWidth }) => strokeWidth)).toEqual([1.65, 2.5, 1.25]);
    expect(sent(seen)[0]?.points[0]).toBeLessThan(80);
  });

  it('형광펜과 흰 붓도 칸에서 바로 쓰고, 아주 가늘어도 0.2 는 남긴다', async () => {
    await writing([toggle, tool('marker'), ...padStroke, tool('white'), ...padStroke, tool('pen'), type('[data-pp-width-range]', '1'), times(4), ...padStroke, act('undo'), act('redo')]);
    expect(drawn()).toHaveLength(3);
    expect(widths()[2]).toBe('0.25');
    expect(shown('[data-pp-mag-svg] g').children).toHaveLength(3);
  });

  it('콕 찍으면 점이 되고, 합쳐 온 사건은 모두 잇는다', async () => {
    const joined = { getCoalescedEvents: () => [{ clientX: 760, clientY: 160 }, { clientX: 790, clientY: 170 }, { clientX: 830, clientY: 190 }] };
    const seen = await writing([toggle, onPad('down', 750, 150), onPad('up', 0, 0), onPad('down', 750, 250), onPad('move', 830, 190, joined), onPad('move', 831, 190, { getCoalescedEvents: () => [] }), onPad('up', 0, 0), act('save')],
      { answers: [empty, saved] });
    expect(sent(seen).map(({ points }) => points.length)).toEqual([4, 8]);
  });

  it('쓰던 중에 끊기거나, 다른 펜 · 손가락 · 마우스 단추가 와도 같다', async () => {
    await writing([toggle, onPad('down', 750, 150), onPad('move', 780, 190, { pointerId: 2 }), onPad('down', 760, 190, { pointerId: 2 }), onPad('up', 0, 0, { pointerId: 2 }),
      onPad('move', 790, 190), onPad('cancel', 0, 0, { buttons: 0 }), onPad('down', 750, 150, { pointerType: 'touch' }), onPad('move', 780, 150, { pointerType: 'touch' }),
      onPad('up', 0, 0, { pointerType: 'touch' }), onPad('down', 750, 150, { pointerType: 'mouse', button: 2, buttons: 2 }), onPad('down', 700, 150, { pointerType: 'mouse' }), onPad('move', 750, 190, { pointerType: 'mouse' }), onPad('up', 0, 0, { pointerType: 'mouse' })]);
    expect(drawn()).toHaveLength(2);
  });

  it('뜬 펜은 쓰지 않고, 누름 없이 닿으면 새 선을 열고, 떨어지면 끝낸다', async () => {
    const light = { pressure: 0.02 };
    await writing([toggle, onPad('down', 750, 150, light), onPad('move', 760, 150, light), onPad('move', 770, 150), onPad('move', 800, 180), onPad('move', 810, 180, light),
      onPad('move', 820, 200), onPad('move', 860, 220), onPad('up', 0, 0),
      onPad('down', 750, 250, light), onPad('up', 760, 260, { buttons: 1, pressure: 0.5 }), onPad('move', 790, 290), onPad('up', 0, 0)]);
    expect(drawn().length).toBeGreaterThan(1);
  });

  it('지우개는 칸에서 닿은 것을 지우고, 펜의 지우개 단추로도 지운다', async () => {
    const lines = [0, 1, 2].map((nth) => ({ type: 'pen', points: [20, 20 + nth * 60, 200, 20 + nth * 60], stroke: '#000000', strokeWidth: 3 }));
    const left = noteStep(() => drawn().length);
    const near = [onPad('down', 760, 100 + 25), onPad('move', 760, 100 + 35), onPad('move', 760, 100 + 30), onPad('move', 762, 100 + 145), onPad('up', 0, 0)];
    const seen = await writing([toggle, tool('erase'), ...near, left, act('undo'), left, tool('pen'),
      onPad('down', 760, 128, { button: 5, buttons: 32 }), onPad('move', 762, 129, { buttons: 32 }), onPad('up', 0, 0), left], { answers: [noted(lines)] });
    expect(memos(seen)[1]).toBe(3);
    expect(memos(seen)[0]).toBeLessThan(3);
    expect(memos(seen)[2]).toBeLessThan(3);
  });

  it('쓰는 도중에 되돌리면 모두 다시 그린다', async () => {
    await writing([toggle, ...padStroke, onPad('down', 750, 250), onPad('move', 800, 280), act('undo'), onPad('move', 850, 290), onPad('up', 0, 0)]);
    await writing([toggle, ...padStroke, onPad('down', 750, 250), onPad('move', 800, 280), act('cancel'), act('drop'), onPad('move', 850, 290), onPad('up', 0, 0)]);
    expect(document.querySelector('[data-pp-ink]')).toBeNull();
  });
});

describe('도면으로 넘긴다', () => {
  it('화살표와 화이트 네모는 도면 쪽에서 쓰고, 긋는 동안 칸에도 보인다', async () => {
    const wet = noteStep(() => shown('[data-pp-mag-svg]').lastElementChild?.innerHTML ?? '');
    const drag = [onPad('down', 750, 150), onPad('move', 900, 250), wet, onPad('up', 900, 250), wet];
    const seen = await writing([toggle, tool('arrow'), ...drag, tool('white'), click('[data-pp-wmode="rect"]'), ...drag, act('save')], { answers: [empty, saved] });
    expect(memos(seen)).toEqual([expect.stringContaining('polygon'), '', expect.stringContaining('rect'), '']);
    expect(sent(seen).map((object) => [object.type, object.strokeWidth])).toEqual([['arrow', 1.65], ['rect', undefined]]);
  });

  it('마우스로도 넘기고, 끊기면 도면 쪽도 끊는다', async () => {
    await writing([toggle, tool('arrow'), onPad('down', 750, 150, { pointerType: 'mouse' }), onPad('move', 900, 250, { pointerType: 'mouse' }), onPad('move', 900, 260, { pointerId: 3 }), onPad('cancel', 900, 250, { pointerType: 'mouse' })]);
    expect(drawn()).toHaveLength(1);
  });

  it('긋다가 돋보기를 꺼도 고른 굵기로 이어진다', async () => {
    await writing([toggle, tool('arrow'), onPad('down', 750, 150), toggle, onPad('move', 900, 250), onPad('up', 900, 250), toggle]);
    expect(drawn()).toHaveLength(1);
  });

  it('글 칸은 칸에서 짚은 자리에 뜨고, 칸의 오른쪽을 넘으면 민다', async () => {
    const left = noteStep(() => shown(field).style.left);
    const tap = [onPad('down', 1100, 200), onPad('up', 1100, 200), left];
    const seen = await writing([toggle, tool('text'), ...tap, type(field, '홈 파기'), act('undo'), setBox('text', 1088, 180, 200, 40), ...tap, setBox('text', 100, 180, 0, 0), ...tap, setBox('text', 3000, 180, 200, 40), ...tap]);
    expect(memos(seen)).toEqual(['1088px', '1004px', '1088px', '8px']);
  });
});

describe('도면 위의 틀을 끈다', () => {
  const sizeOf = (): number[] => view().split(' ').map(Number);
  /** 틀 안쪽 한 점. 쓰는 층이 기록 좌표의 반 크기라 (100, 60)에 반을 더한다. */
  const drag = (x: number, y: number, values: Record<string, unknown> = {}): Step[] => [
    onBoard('down', x, y, values), seeing, onBoard('move', x + 100, y + 100, values), seeing, onBoard('up', x + 100, y + 100, values)];

  it('펜 · 마우스로 끌면 칸이 따라오고, 놓은 자리가 줄의 시작이 된다', async () => {
    const seen = await writing([toggle, ...drag(110, 70), next, line, seeing, click('[data-pp-mag-toggle]'), toggle,
      ...drag(210, 330, { pointerType: 'mouse' }), ...drag(320, 440, { pointerType: 'mouse', button: 2, buttons: 2 })]);
    const lefts = memos(seen).map((text) => Number(String(text).split(' ')[0]));
    expect(lefts).toEqual([0, 200, 200, 200, 400, 400, 400]);
    expect(drawn()).toHaveLength(0);
  });

  it('틀 밖에서 누르면 도면에 쓰고, 끄는 동안에는 단추가 듣지 않는다', async () => {
    const seen = await writing([toggle, ...stroke(onBoard, [800, 500], [820, 520]), onBoard('down', 110, 70), next, seeing, onBoard('move', 900, 900, { pointerId: 5 }), onBoard('down', 115, 75, { pointerId: 5 }),
      onBoard('move', 3000, 3000), noteStep(() => mag().view()), noteStep(() => mag().view()), onBoard('cancel', 0, 0), noteStep(() => mag().view())]);
    expect(drawn()).toHaveLength(1);
    expect(memos(seen)[0]).toMatch(/^0 0 /);
    expect(sizeOf()[0]).toBeGreaterThan(900);
  });

  it('손가락으로 끄는 동안에는 도면이 함께 움직이지 않는다', async () => {
    const touch = (name: string, count: number): Step => () => {
      const fingers = Array.from({ length: count }, (_, identifier) => ({ identifier, clientX: 110, clientY: 70, radiusX: 9, radiusY: 9 }));
      const heard: unknown[][] = [];
      let reached = false;
      const listen = (): void => { reached = true; };
      shown('[data-pp-v-zoom]').addEventListener(`touch${name}`, listen);
      send(shown('[data-pp-ink]'), `touch${name}`, { touches: fingers, changedTouches: fingers }, heard);
      shown('[data-pp-v-zoom]').removeEventListener(`touch${name}`, listen);
      noteStep(() => reached)();
    };
    const finger = { pointerType: 'touch' };
    const seen = await writing([toggle, touch('start', 1), touch('end', 0), onBoard('down', 110, 70, finger), touch('start', 1), onBoard('move', 210, 170, finger), touch('move', 1), onBoard('up', 210, 170, finger), touch('end', 1), touch('end', 0), touch('start', 1)]);
    expect(memos(seen)).toEqual([true, true, false, false, false, false, true]);
  });
});

describe('태블릿 앱 다리에 내놓는 것', () => {
  it('칸이 보이는 자리와 줄인 굵기를 알리고, 앱이 넣은 사건으로 쓴다', async () => {
    const pen = { bubbles: true, cancelable: true, pointerId: 9001, pointerType: 'pen', pressure: 0.5, buttons: 1, button: 0 };
    const feed = (name: string, x: number, y: number, more: object = {}): Step => () => mag().feed(`pointer${name}`, { ...pen, clientX: x, clientY: y, ...more });
    const look = noteStep(() => [mag().view(), mag().width(5)]);
    const seen = await writing([look, feed('down', 750, 150), toggle, look, tool('arrow'), feed('down', 750, 150), feed('move', 900, 250), feed('up', 900, 250, { buttons: 0, pressure: 0 })]);
    expect(memos(seen)).toEqual([[null, 5], [expect.objectContaining({ zoom: 3, fx: 0, rect: { x: 700, y: 100, w: 512, h: 400 } }), 1.65]]);
    expect(drawn()).toHaveLength(1);
  });
});
