/** 그림 판에서 고르고 끌고 돌리는 일이 옛것과 같은지 본다. */
import { expect, onTestFinished, test, vi } from 'vitest';
import type { Point } from '../../../frontend/drawing_wizard/core/types';
import { drawing, everything, sameInBoth, type Hands } from './both-wizards';
import { runNew } from './new-wizard';
import { openWizard } from './old-wizard';

type Keys = Record<string, unknown>;
type Fired = Konva.Node & { fire(name: string, event: object, bubble?: boolean): void; dragBoundFunc(): (at: Point) => Point; isDragging(): boolean; startDrag(): void };

const ITEMS = [
  { id: 't', type: 'text', text: '글', x: 100, y: 300 },
  { id: 'p', type: 'text', text: '[SR]\n', x: 300, y: 300 },
  { id: 'g', type: 'image', key: 'k', x: 500, y: 300, w: 100, h: 80 },
  { id: 'r', type: 'rect', x: 700, y: 300, w: 60, h: 40 },
  { id: 'l', type: 'arrow', points: [100, 500, 200, 560] },
  { id: 'z', type: 'rect', x: 900, y: 300, w: 60, h: 40, locked: true },
];

const node = (hands: Hands, id: string): Fired => hands.get<Record<string, Fired>>('nodeById')[id]!;
const frame = (hands: Hands): Fired & Konva.Transformer => hands.get('transformer');
const board = (hands: Hands): Fired => hands.get('konvaStage');
const choose = (hands: Hands, ids: string[]): void => { hands.set('selectedIds', ids); hands.call('applySelection'); };
const fire = (at: Fired, name: string, evt?: Keys, bubble = false): void => { at.fire(name, evt ? { evt } : {}, bubble); };
const key = (type: string, shiftKey: boolean): void => { window.dispatchEvent(new KeyboardEvent(type, { shiftKey })); };

/** 밖에 알린 일을 모은다. */
function listen(hands: Hands): unknown[] {
  const told: unknown[] = [];
  hands.get<Record<string, unknown[]>>('coreHandlers').moved = [(data: unknown) => { told.push(data); }];
  return told;
}

/** 막대가 떠 있는 자리. 안에 든 단추는 다른 시험이 본다. */
const bar = (id: string): unknown => { const el = document.getElementById(id)!; return [el.hidden, el.className, el.style.cssText]; };

/** 고른 것을 두른 틀의 손잡이 자리. */
const corners = (hands: Hands): unknown => ['.top-left', '.bottom-right', '.rotater'].map((name) => { const one = frame(hands).findOne(name); return one && [one.x(), one.y()]; });

/** 할 일을 하나씩 하며 그때마다 모두 적는다. */
const watch = (hands: Hands, steps: (() => void)[]): unknown[] => {
  const told = listen(hands);
  document.getElementById('dws-canvas')!.getBoundingClientRect = () => ({ left: 0, top: 0, right: 1478, bottom: 1040, width: 1478, height: 1040 }) as DOMRect;
  return steps.map((step) => { step(); return [everything(hands), told.slice(), document.querySelectorAll('[contenteditable="true"]').length, bar('dws-minitoolbar'), bar('dws-aligntoolbar'), corners(hands)]; });
};

test.each([{}, { shiftKey: true }, { ctrlKey: true }, { metaKey: true }, { altKey: true }, undefined])('누르면(%o) 옛것과 같은 것을 고르고 자리표를 연다', async (evt) => {
  await sameInBoth(drawing(ITEMS), (hands) => ['t', 'g', 'z', 'p', 'l', 'p'].flatMap((id) => watch(hands, [
    () => { if (evt) fire(node(hands, id), 'mousedown', evt); else hands.call('selectSingle', id); },   // Konva 는 글쇠 없는 mousedown 을 만들지 않는다
    () => { fire(node(hands, id), 'click', evt); },
  ])));
});

test('자리표는 하나만 골라 그냥 눌렀을 때만 옛것처럼 열린다', async () => {
  const seen = await sameInBoth(drawing([...ITEMS, { id: 'q', type: 'text', text: '[EP]', locked: true, x: 5, y: 5 }]), (hands) => {
    const bubbled: string[] = [];
    board(hands).on('click tap', () => { bubbled.push('판'); });
    return watch(hands, [
      () => { choose(hands, ['p', 't']); fire(node(hands, 'p'), 'click', {}, true); },
      () => { choose(hands, ['q']); fire(node(hands, 'q'), 'click', {}, true); },
      () => { hands.call('setAnnoMode', 'rect'); fire(node(hands, 'p'), 'click', {}, true); },
      () => { hands.call('setAnnoMode', 'select'); choose(hands, ['p']); fire(node(hands, 'p'), 'tap', {}, true); },
    ]).concat(bubbled);
  });
  expect(seen.slice(4)).toEqual(['"판"', '"판"', '"판"']);   // 자리표를 연 누름은 판까지 가지 않는다
});

test('그리는 중이면 누르거나 끌어도 옛것처럼 고른 것이 바뀌지 않는다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => watch(hands, [
    () => { choose(hands, ['r']); hands.call('setAnnoMode', 'rect'); fire(node(hands, 't'), 'mousedown', {}); fire(node(hands, 't'), 'dragstart', {}); },
  ]));
});

test('스포이트를 켠 채 누르면 색만 가져오고, 고른 것과 자리표는 그대로다', async () => {
  await openWizard(drawing(ITEMS));
  const picked: unknown[] = [];
  vi.doMock('../../../frontend/drawing_wizard/core/object-actions', async (actual) => ({ ...await actual<object>(), eyedropArmed: true, pickEyedropColor: (id: unknown) => { picked.push(id); } }));
  onTestFinished(() => { vi.doUnmock('../../../frontend/drawing_wizard/core/object-actions'); });
  await runNew();
  const { nodeById } = await import('../../../frontend/drawing_wizard/core/selection');
  const { wiz } = await import('../../../frontend/drawing_wizard/core/state');
  const placeholder = (nodeById as Record<string, unknown>).p as Fired;
  fire(placeholder, 'mousedown', {});
  fire(placeholder, 'click', {});
  expect([picked, wiz.selectedIds, document.querySelectorAll('[contenteditable="true"]').length]).toEqual([['p'], [], 0]);
});

test.each([['하나', ['t']], ['그림', ['g']], ['도형', ['r']], ['화살표', ['l']], ['여럿', ['t', 'g', 'r']], ['도형 여럿', ['r', 'l']]] as const)('%s 를 끌고 늘린 결과가 옛것과 같다', async (_name, ids) => {
  await sameInBoth(drawing(ITEMS), (hands) => {
    const many = ids.length > 1;
    const all = (name: string, evt: Keys): void => { ids.forEach((id) => { fire(node(hands, id), name, evt); }); if (many) fire(frame(hands), name, evt); };
    const move = (): void => { ids.forEach((id) => { const one = node(hands, id); one.position({ x: one.x() + 31.4, y: one.y() - 12.2 }); }); };
    return [{}, { altKey: true }].flatMap((evt) => watch(hands, [
      () => { choose(hands, [...ids]); all('dragstart', evt); },
      () => { move(); all('dragmove', evt); },
      () => { all('dragend', evt); },
      () => { choose(hands, [...ids]); all('transformstart', evt); },
      () => { ids.forEach((id) => { const one = node(hands, id); one.scale({ x: 1.5, y: 1.25 }); one.rotation(15); }); all('transform', evt); },
      () => { all('transformend', evt); },
      () => { hands.call('undo'); },
    ]));
  });
});

test('잠갔거나 손가락으로 끌면 옛것처럼 멈춘다', async () => {
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    const stopped: string[] = [];
    const drag = (at: Fired, name: string): void => { at.stopDrag = () => { stopped.push(name); }; fire(at, 'dragstart', { altKey: true }); };
    return [...watch(hands, [
      () => { drag(node(hands, 'z'), '잠근 것'); },
      () => { fire(board(hands), 'pointerdown', { pointerType: 'touch' }); drag(node(hands, 't'), '손가락'); },
      () => { choose(hands, ['t', 'r']); drag(frame(hands), '손가락 여럿'); drag(node(hands, 'r'), '손가락 하나'); },
      () => { fire(board(hands), 'pointerdown', { pointerType: 'pen' }); drag(node(hands, 'r'), '펜'); },
    ]), stopped];
  });
  expect(seen[4]).toMatch(/^\["잠근 것","손가락","손가락 여럿","손가락 하나"/);
  expect(seen[4]).not.toContain('펜');
});

test('Alt 로 끌 때 200개를 넘기면 옛것처럼 사본을 만들지 않는다', async () => {
  const many = (count: number): object[] => Array.from({ length: count }, (_, index) => ({ id: `o${index}`, type: 'rect', x: index, y: 300, w: 10, h: 10 }));
  for (const count of [199, 200]) {
    const seen = await sameInBoth(drawing(many(count)), (hands) => {
      fire(node(hands, 'o3'), 'dragstart', { altKey: true });
      fire(node(hands, 'o3'), 'dragend');
      return [everything(hands), hands.state.sheets[0]!.objects.map((one) => one.id)];
    });
    expect(String(seen[0]).includes('200개를 넘어')).toBe(count === 200);
  }
});

test('사본은 옛것처럼 끄는 것 바로 아래 층에 놓이고, 없는 것은 건너뛴다', async () => {
  await sameInBoth(drawing(ITEMS), (hands) => watch(hands, [
    () => { choose(hands, ['t', '없음', 'g']); fire(frame(hands), 'dragstart', { altKey: true }); fire(node(hands, 't'), 'dragstart', { altKey: true }); },
    () => { fire(frame(hands), 'dragend'); fire(frame(hands), 'dragstart', { altKey: true }); },
  ]).concat(hands.state.sheets[0]!.objects.map((one) => [one.id, node(hands, one.id).zIndex()])));
});

test('Shift 를 누르고 끌면 옛것과 같은 방향으로만 간다', async () => {
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    const paths: [boolean, number, number][] = [[false, 9, 9], [true, 3, 3], [true, 5.9, 0], [true, 6, 6], [true, 7, 60], [false, 8, 8], [true, 5, 70], [true, 90, 71], [true, 1, 1]];
    choose(hands, ['t', 'g']);
    const back = frame(hands).findOne('.back') as Fired;
    return [node(hands, 't'), back].flatMap((at) => {
      const bound = at.dragBoundFunc();
      const start = at.absolutePosition();
      const go = (): unknown[] => paths.map(([shift, dx, dy]) => { key('keydown', shift); return bound({ x: start.x + dx, y: start.y + dy }); });
      const before = go();
      fire(at, 'dragstart');
      const during = go();
      fire(at, 'dragend');
      return [...before, ...during, ...go()];
    });
  });
  expect(new Set(seen).size).toBeGreaterThan(8);
});

test('Shift 를 누르는 동안에만 옛것처럼 15도씩 돈다', async () => {
  const seen = await sameInBoth(drawing(ITEMS), (hands) => {
    const steps: (() => void)[] = [
      () => undefined, () => { key('keydown', true); }, () => { key('keydown', true); }, () => { key('keyup', false); },
      () => { window.dispatchEvent(new PointerEvent('pointermove', { shiftKey: true })); }, () => { window.dispatchEvent(new Event('blur')); },
      () => { document.body.addEventListener('pointerdown', (event) => { event.stopPropagation(); }); document.body.dispatchEvent(new PointerEvent('pointerdown', { shiftKey: true, bubbles: true })); },
    ];
    return steps.map((step) => { step(); return [frame(hands).rotationSnaps(), frame(hands).rotationSnapTolerance()]; });
  });
  expect(new Set(seen).size).toBe(2);
});

test('Alt 를 누른 채 올려놓은 곳에 따라 옛것처럼 복사 커서를 보인다', async () => {
  const run = (canSave: boolean): Promise<unknown[]> => sameInBoth({ loaded: { ...drawing([...ITEMS, { id: 'w', type: 'text', text: '가나', x: 5, y: 5, runs: [{ t: '가', c: '#ff0000', b: true }, { t: '나', c: '#000000', b: false }] }]).loaded, can_save: canSave } }, (hands) => {
    choose(hands, ['t', 'g']);
    const group = hands.get<Record<string, Konva.Group>>('nodeById').w!;
    const spots: Fired[] = [node(hands, 't'), board(hands), group.findOne('Text') as Fired, frame(hands).findOne('.back') as Fired, frame(hands).findOne('.top-left') as Fired, node(hands, 'g')];
    const has = (): boolean => document.getElementById('dws-anno')!.classList.contains('dws-alt-copy');
    const seen = spots.flatMap((target) => [true, false].map((altKey) => {
      fire(target, 'mousemove', { altKey }, true);
      const hover = has();
      hands.call('syncAltCopyCursor', true);
      const pressed = has();
      hands.call('syncAltCopyCursor', false);
      return [hover, pressed, has()];
    }));
    hands.call('setAnnoMode', 'rect');
    hands.call('syncAltCopyCursor', true);
    return [...seen, has()];
  });
  expect(new Set(await run(true)).size).toBe(4);
  expect(new Set(await run(false)).size).toBe(2);
});

test('누른 자리를 옛것과 같은 도면 좌표로 바꾼다', async () => {
  await sameInBoth(drawing([]), (hands) => {
    document.getElementById('dws-anno')!.getBoundingClientRect = () => ({ left: 13, top: 7 }) as DOMRect;
    return [hands.call('pointerLogical', { clientX: 113, clientY: 57.5 })];
  });
});

test('볼 수만 있으면 옛것처럼 고르거나 끌리지 않는다', async () => {
  await sameInBoth({ loaded: { ...drawing(ITEMS).loaded, can_save: false } }, (hands) => watch(hands, [() => { ['mousedown', 'click', 'dragstart', 'dragend'].forEach((name) => { fire(node(hands, 'p'), name, {}); }); }]));
});

test('글을 두 번 누르면 옛것처럼 고치기가 열리고, 잠근 글은 열리지 않는다', async () => {
  const runs = [{ t: '가', c: '#ff0000', b: true }, { t: '나', c: '#000000', b: false }];
  const texts = [{ id: 'a', type: 'text', text: '글', x: 5, y: 5 }, { id: 'b', type: 'text', text: '가나', runs, x: 5, y: 50 }, { id: 'c', type: 'text', text: '잠금', locked: true, x: 5, y: 90 }, { id: 'd', type: 'text', text: '가나', runs, locked: true, x: 5, y: 150 }];
  for (const { id } of texts) {
    await sameInBoth(drawing(texts), (hands) => {
      const heard: string[] = [];
      board(hands).on('dblclick', () => { heard.push('판'); });
      return watch(hands, [() => { fire(node(hands, id), 'dblclick', {}, true); vi.advanceTimersByTime(50); }]).concat(heard);
    });
  }
});
