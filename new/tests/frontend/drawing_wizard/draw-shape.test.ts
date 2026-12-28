/** 도구를 바꾸고 도형과 획을 그리고 지우는 일이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { PEN_MAX_COORDS, PEN_MIN_STEP_SQ } from '../../../frontend/drawing_wizard/core/config';
import { drawing, sameInBoth, type Hands } from './both-wizards';
import { giveColors, mouse, pen, press, watch } from './draw-kit';
import { mixer } from './mixed-values';

const ITEMS = [
  { id: 't', type: 'text', text: '가나', runs: [{ t: '가', c: '#e03131', b: false }, { t: '나', c: '#000000', b: true }], x: 100, y: 300 },
  { id: 'r', type: 'rect', x: 700, y: 310, w: 61, h: 40, stroke: '#e03131', strokeWidth: 3 },
  { id: 'n', type: 'pen', points: [300, 500, 310, 520, 330, 505], stroke: '#ffd43b', strokeWidth: 12 },
  { id: 'z', type: 'rect', x: 900, y: 300, w: 60, h: 40, locked: true },
];
const MODES = ['select', 'text', 'rect', 'ellipse', 'arrow', 'line', 'pen', 'eraser'];
const ways = (can: boolean): Parameters<typeof sameInBoth>[0] => ({ loaded: { ...drawing(ITEMS).loaded, can_save: can } });
const node = (hands: Hands, id: string): unknown => hands.get<Record<string, unknown>>('nodeById')[id];

test.each([true, false])('도구와 펜 판을 어떻게 바꿔도 단추 · 도움말 · 끌 수 있는 것이 옛것과 같다(고칠 수 있음: %s)', async (can) => {
  const colors = [...document.querySelectorAll('[data-pen-color]')].map((one) => one.getAttribute('data-pen-color'));
  await sameInBoth(ways(can), (hands) => watch(hands, [
    () => { hands.call('selectById', 'r'); },
    ...MODES.concat(MODES.slice().reverse()).map((mode) => () => { hands.call('setAnnoMode', mode); }),
    () => { hands.call('setAnnoMode', 'pen'); },
    ...['hi', 'pen', '모름', null, 'hi'].map((mode) => () => { hands.call('setPenMode', mode); return hands.get('penMode'); }),
    ...['#1c62d6', '#1C62D6', '#A3E635', '모름', null, ...colors].flatMap((color) => ['setPenColor', 'setHiColor'].map((name) => () => { hands.call(name, color); return [hands.get('penColor'), hands.get('hiColor')]; })),
    ...[2, 7, 12, 20, 0, 99, NaN].flatMap((width) => ['setPenWidth', 'setHiWidth'].map((name) => () => { hands.call(name, width); return [hands.get('penWidth'), hands.get('hiWidth')]; })),
  ]));
});

/** [처음 자리, 놓은 자리] */
const DRAGS = [[100, 100, 180, 150], [300, 300, 220, 260], [100, 100, 107, 107], [100, 100, 108, 100], [100, 100, 106, 106], [100, 100, 100, 91], [50.4, 60.6, 90.5, 200.2]] as const;

test.each([{}, { shiftKey: true }])('도형을 끌어 그리면(%o) 그리는 동안의 모습과 시트에 들어간 것이 옛것과 같다', async (keys) => {
  await sameInBoth(drawing(ITEMS), (hands) => watch(hands, ['rect', 'ellipse', 'arrow', 'line'].flatMap((mode) => DRAGS.flatMap(([x, y, toX, toY]) => [
    () => { hands.call('setAnnoMode', mode); return press(hands, mouse('mousedown', x, y)); },
    () => { window.dispatchEvent(mouse('mousemove', (x + toX) / 2, (y + toY) / 2, keys)); },
    () => { window.dispatchEvent(mouse('mousemove', toX, toY, keys)); },
    () => { window.dispatchEvent(mouse('mouseup', toX, toY, keys)); },
    () => { window.dispatchEvent(mouse('mousemove', 0, 0)); window.dispatchEvent(mouse('mouseup', 0, 0)); },
  ]))));
});

test('선 색과 굵기를 바꾸면 옛것처럼 다음 도형만 따라가고, 획에서 바꾼 것은 따라가지 않는다', async () => {
  const draw = (hands: Hands): void => {
    hands.call('setAnnoMode', 'rect'); press(hands, mouse('mousedown', 100, 100)); window.dispatchEvent(mouse('mouseup', 200, 200));
  };
  const seen = await sameInBoth(drawing(ITEMS), (hands) => watch(hands, [
    ['r', { stroke: '#1c62d6' }], ['n', { stroke: '#00ff00' }], ['n', { strokeWidth: 9 }], ['r', { strokeWidth: 1 }], ['t', { stroke: '#123456' }], ['없음', { stroke: '#123456' }],
  ].flatMap(([id, patch]) => [() => { hands.call('selectById', id); hands.call('updateSelectedShape', patch); }, () => { draw(hands); return hands.state.sheets[0]!.objects.slice(-1); }])));
  expect(seen[3]).toContain('\\"stroke\\":\\"#1c62d6\\"');
});

test('도형을 그리다 시트가 사라지면 옛것처럼 아무것도 넣지 않는다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => {
    hands.call('setAnnoMode', 'rect');
    press(hands, mouse('mousedown', 100, 100));
    hands.state.sheets.length = 0;
    window.dispatchEvent(mouse('mouseup', 300, 300));
    return [hands.get('shapeDrawActive'), hands.get('undoStack'), hands.get('annoMode'), press(hands, mouse('mousedown', 1, 1))];
  });
});

test.each([true, false])('그림 판을 누르면 도구마다 옛것과 같은 일을 한다(고칠 수 있음: %s)', async (can) => {
  await sameInBoth(ways(can), (hands) => {
    giveColors();
    document.elementFromPoint = () => null;
    const stop = (): void => { window.dispatchEvent(mouse('mouseup', 400, 400)); (hands.get('commitActiveEdit') as (() => void) | null)?.(); };
    return watch(hands, MODES.flatMap((mode) => [{}, { ctrlKey: true }, { metaKey: true }].flatMap((keys) => ['빈 데', 'r'].flatMap((where) => [
      () => { hands.call('selectById', 'r'); hands.call('setAnnoMode', mode); },
      () => press(hands, mouse('mousedown', 400, 400, keys), where === 'r' ? node(hands, 'r') : undefined),
      stop,
    ]))));
  });
});

test('한 번 누른 것이 두 번 오면 옛것처럼 한 번만 받는다', async () => {
  const again = [[1000, 0, 0], [1049, 0, 0], [1049, 1.9, 1.9], [1050, 0, 0], [1051, 2, 0], [1052, 2, 2], [5000, 2, 2]] as const;
  await sameInBoth(drawing(ITEMS), (hands) => watch(hands, again.map(([at, x, y]) => () => {
    hands.call('setAnnoMode', 'rect');
    const taken = press(hands, mouse('mousedown', 100 + x, 100 + y, {}, 900000 + at));
    window.dispatchEvent(mouse('mouseup', 100, 100));
    return taken;
  })));
});

test('글을 고치다 판을 누르면 방금 연 칸은 두고, 아니면 옛것처럼 마친 뒤 고르기에서만 거기서 끝난다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => {
    giveColors();
    return watch(hands, ['select', 'text', 'rect'].flatMap((mode) => [0, 449, 450].flatMap((wait) => [
      () => { hands.call('setAnnoMode', mode); hands.call('startEditText', node(hands, 't')); vi.setSystemTime(Date.now() + wait); return press(hands, mouse('mousedown', 400, 400)); },
      () => { window.dispatchEvent(mouse('mousemove', 480, 480)); window.dispatchEvent(mouse('mouseup', 480, 480)); hands.get<(() => void) | null>('commitActiveEdit')?.(); },
    ])));
  });
});

test('그리기를 마치면 옛것처럼 창에서 듣던 것을 모두 그친다', async () => {
  const add = window.addEventListener.bind(window), remove = window.removeEventListener.bind(window);
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    const heard = new Map<string, number>();
    const count = (by: number) => (name: unknown): void => { heard.set(String(name), (heard.get(String(name)) ?? 0) + by); };
    vi.spyOn(window, 'addEventListener').mockImplementation((...given: Parameters<typeof add>) => { count(1)(given[0]); add(...given); });
    vi.spyOn(window, 'removeEventListener').mockImplementation((...given: Parameters<typeof remove>) => { count(-1)(given[0]); remove(...given); });
    const left = ['rect', 'pen', 'eraser'].map((mode) => {
      hands.call('setAnnoMode', mode);
      if (mode === 'rect') press(hands, mouse('mousedown', 100, 100)); else down(hands, pen('pointerdown', 100, 100));
      const during = [...heard];
      window.dispatchEvent(mouse('mouseup', 200, 200)); window.dispatchEvent(pen('pointerup', 200, 200));
      return [during, [...heard]];
    });
    vi.restoreAllMocks();
    return left;
  });
  expect(seen[0]).toBe('[[["mousemove",1],["mouseup",1]],[["mousemove",0],["mouseup",0]]]');
});

test('획이 나뉜 바로 그 자리에서 떼거나, 아주 조금씩 움직여도 옛것과 같다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => {
    hands.call('setAnnoMode', 'pen');
    const slide = (steps: number, far: number) => (): void => {
      down(hands, pen('pointerdown', 100, 100));
      for (let i = 1; i <= steps; i += 1) window.dispatchEvent(pen('pointermove', 100 + i * far, 100));
    };
    const lift = (): unknown => { window.dispatchEvent(pen('pointerup', 0, 0)); return hands.get('dirty'); };
    return watch(hands, [PEN_MAX_COORDS / 2 - 2, PEN_MAX_COORDS / 2 - 1, PEN_MAX_COORDS / 2].flatMap((steps) => [slide(steps, 3), lift]).concat([Math.sqrt(PEN_MIN_STEP_SQ), 0.5].flatMap((far) => [slide(4, far), lift])));
  });
});

test('색을 가져오다 빈 데를 누르면 옛것처럼 그만두기만 한다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => watch(hands, [
    () => { hands.call('selectById', 'r'); hands.call('armEyedrop'); return press(hands, mouse('mousedown', 10, 10), node(hands, 'z')); },
    () => [press(hands, mouse('mousedown', 10, 10)), hands.get('eyedropArmed')],
  ]));
});

test('빈 데를 두 번 누르면 옛것처럼 밑의 양식 칸으로 간다', async () => {
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    const cell = document.querySelector('#dws-form [data-dws-form-key="customer_name"]')!;
    const inner = cell.appendChild(document.createElement('b')), form = document.getElementById('dws-form')!;
    return [cell, inner, form, document.body, null].flatMap((under) => ['select', 'text'].flatMap((mode) => ['빈 데', 'r'].map((where) => {
      (document.activeElement as HTMLElement | null)?.blur();
      const passed: string[] = [];
      document.elementFromPoint = (x, y) => { passed.push(`${x},${y},${document.getElementById('dws-anno')!.style.pointerEvents}`); return under; };
      hands.call('setAnnoMode', mode);
      hands.call('onStageDblClick', { evt: mouse('dblclick', 30, 40), target: where === 'r' ? node(hands, 'r') : hands.get('konvaStage') });
      return [document.activeElement === cell, passed, document.getElementById('dws-anno')!.style.pointerEvents];
    })));
  });
  expect(seen[0]).toBe('[true,["30,40,none"],""]');
});

const down = (hands: Hands, evt: PointerEvent): boolean => { hands.call('onStagePointerDown', { evt }); return evt.defaultPrevented; };

test.each([true, false])('무엇으로 누르느냐에 따라 옛것처럼 긋거나 지우거나 가만히 있는다(고칠 수 있음: %s)', async (can) => {
  await sameInBoth(ways(can), (hands) => watch(hands, MODES.flatMap((mode) => ['pen', 'mouse', 'touch', ''].flatMap((pointerType) => [
    () => { hands.call('setAnnoMode', mode); return down(hands, pen('pointerdown', 320, 400, { pointerType })); },
    () => down(hands, pen('pointerdown', 320, 410, { pointerId: 2 })),   // 긋는 중에 또 누른 것
    () => { const moved = pen('pointermove', 330, 420), other = pen('pointermove', 600, 600, { pointerId: 2 }); window.dispatchEvent(other); window.dispatchEvent(moved); return [moved.defaultPrevented, other.defaultPrevented]; },
    () => { window.dispatchEvent(pen('pointerup', 330, 420, { pointerId: 2 })); },
    () => { window.dispatchEvent(pen('pointerup', 330, 420)); window.dispatchEvent(pen('pointermove', 1, 1)); },
  ]))));
});

test.each(['pen', 'hi'])('그은 획의 점과 모양이 옛것과 같고, 너무 길면 같은 데서 나뉜다(%s)', async (mode) => {
  const mix = mixer(31);
  const strokes = Array.from({ length: 12 }, (_, index) => ({ count: index === 5 ? 450 : mix.pick([0, 1, 2, 30]), end: mix.pick(['pointerup', 'pointercancel']) }));
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    hands.call('setAnnoMode', 'pen');
    hands.call('setPenMode', mode);
    return watch(hands, strokes.flatMap(({ count, end }) => [
      () => down(hands, pen('pointerdown', 100, 100)),
      () => { for (let i = 0; i < count; i += 1) window.dispatchEvent(pen('pointermove', 100 + i * (i % 3), 100 + i % 7 * 1.3)); },
      () => { window.dispatchEvent(pen(end, 100, 100, { pointerId: end === 'pointercancel' ? 9 : 1 })); return hands.state.sheets[0]!.objects.length; },
    ]).concat(() => { hands.call('undo'); }));
  });
  expect(seen.length).toBe(37);
});

test('시트에 200개가 찼거나 시트가 없으면 옛것처럼 획을 넣지 않는다', async () => {
  const many = Array.from({ length: 199 }, (_, index) => ({ id: `o${index}`, type: 'rect', x: index, y: 300, w: 10, h: 10 }));
  await sameInBoth(drawing(many), (hands) => {
    const stroke = (length: number, spoil?: () => void): unknown => {
      down(hands, pen('pointerdown', 100, 100));
      for (let i = 1; i < length; i += 1) window.dispatchEvent(pen('pointermove', 100 + i * 3, 100));
      spoil?.();
      window.dispatchEvent(pen('pointerup', 100, 100));
      return [hands.state.sheets[0]?.objects.length, hands.get<unknown[]>('undoStack').length, hands.get('dirty'), [...document.querySelectorAll('.dws-toast')].map((one) => one.textContent)];
    };
    hands.call('setAnnoMode', 'pen');
    return [stroke(5), stroke(5), stroke(210), stroke(5, () => { hands.state.sheets.length = 0; })];
  });
});

test('지우개로 문지르면 옛것처럼 닿은 것만 지우고 되돌리기는 하나만 남는다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => {
    const stage = hands.get<Konva.Stage>('konvaStage');
    let under: unknown = null;
    Object.defineProperty(stage, 'getIntersection', { value: () => under });
    const over = (id: string): void => { const one = node(hands, id) as Konva.Group; under = id === 't' ? one.find('Text')[0] ?? one : one; };
    const slide = (id: string): void => { over(id); window.dispatchEvent(pen('pointermove', 5, 5)); };
    hands.call('setAnnoMode', 'eraser');
    return watch(hands, [
      () => { under = null; return down(hands, pen('pointerdown', 1, 1)); }, () => { window.dispatchEvent(pen('pointerup', 1, 1)); },
      () => { over('n'); return down(hands, pen('pointerdown', 1, 1)); }, () => { slide('z'); }, () => { slide('t'); }, () => { under = hands.get('konvaLayer'); window.dispatchEvent(pen('pointermove', 5, 5)); },
      () => { window.dispatchEvent(pen('pointerup', 1, 1)); return hands.get<unknown[]>('undoStack').length; }, () => { hands.call('undo'); },
    ]);
  });
});
