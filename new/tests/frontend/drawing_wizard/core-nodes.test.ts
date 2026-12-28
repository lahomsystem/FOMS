/** 시트의 것이 그림 판에 그려지는 모양과, 바꾼 결과를 시트에 적는 값이 옛것과 같은지 본다. */
import { expect, onTestFinished, test, vi } from 'vitest';
import type { AnnoNode } from '../../../frontend/drawing_wizard/core/types';
import { drawing, everything, sameInBoth, type Hands } from './both-wizards';
import { exact, mixer, type Mixer } from './mixed-values';
import { answered, stageJson } from './old-wizard';

const TYPES = ['text', 'text', 'image', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen', 'pen'];
const RUNS = [[{ t: '빨강', c: '#ff0000', b: true }, { t: ' 검정\n둘째 줄 ', c: '#000000', b: false }, { t: '\n끝', c: '#0000ff', b: true }], [], null];

const object = (mix: Mixer, id: string): Record<string, unknown> => ({
  id, type: mix.pick(TYPES),
  ...mix.build({
    x: [0, 12.6, 640, NaN], y: [0, 95, 700.4], w: [1, 80, 220, 0, null], h: [1, 60, 150, 0], rotation: [0, 90, 33], locked: [true, false], text: ['', '폭 2400\n깊이 600', '상부장', 3],
    size: [14, 20, 21], color: ['#ff0000', 'red'], bold: [true, false], align: ['center', 'left', 'right'], autoWidth: [false, false, true], runs: RUNS,
    points: [[1, 2, 30, 40], [1, 2, 3, 4, 50, 60, 7], [5, 5], null], stroke: ['#00ff00', 'x'], strokeWidth: [1, 3, 16], opacity: [0.35, 1], key: ['orders/1/a.png', 'orders/1/b.png', 'orders/1/none.png', ''],
    flipX: [true, false], flipY: [true, false],
  }),
});

const nodes = (hands: Hands): AnnoNode[] => Object.values(hands.get<Record<string, AnnoNode>>('nodeById'));

/** 그림이 든 노드마다 무엇을 그리는지. 뒤집은 것은 판이고 그대로인 것은 그림이다. */
const pictures = (hands: Hands): unknown => nodes(hands).filter((node) => node.getClassName() === 'Image').map((node) => {
  const source = (node as Konva.Image).image() as HTMLImageElement | HTMLCanvasElement | undefined;
  return [node.getAttr('objId'), source?.tagName, source?.width, source?.getAttribute('src')];
});

test('무엇이든 옛것과 같은 모양으로 그린다', async () => {
  const mix = mixer(21);
  const drawings = Array.from({ length: 40 }, () => mix.many(9, () => 0).map((_zero, at) => object(mix, `o${at}`)));
  const seen = await sameInBoth(drawing([]), async (hands) => {
    hands.page.brush.broken = (src) => src.includes('none');
    const told: number[] = [];
    hands.get<Record<string, (() => void)[]>>('coreHandlers').render = [() => { told.push(Date.now()); }];
    const looks: unknown[] = [];
    for (const objects of drawings) {
      hands.state.sheets[0]!.objects = structuredClone(objects) as never;
      hands.page.brush.drawn.length = 0;
      hands.call('rebuildAnno');
      const before = pictures(hands);
      await answered();
      vi.advanceTimersByTime(100);
      hands.call('rebuildAnno');
      vi.advanceTimersByTime(200);
      looks.push([before, pictures(hands), stageJson(), exact(hands.state.sheets[0]!.objects), hands.page.brush.drawn.filter((one) => /^(translate|scale|drawImage)/.test(one) && !one.includes('256,192')), told.slice(), nodes(hands).map((node) => [node.getAttr('richWidth'), node.getAttr('annoLocked')])]);
    }
    return looks;
  });
  expect(seen.join('')).toContain('CANVAS');
});

test('그림 여럿이 이어서 떠도 옛것처럼 마지막 것이 뜬 뒤 한 번만 알린다', async () => {
  await sameInBoth(drawing([]), async (hands) => {
    const told: number[] = [];
    hands.get<Record<string, (() => void)[]>>('coreHandlers').render = [() => { told.push(Date.now()); }];
    const looks: unknown[] = [];
    const redrawn = vi.spyOn(hands.get<Konva.Layer>('konvaLayer'), 'batchDraw');
    const asked = vi.spyOn(HTMLImageElement.prototype, 'src', 'set');
    onTestFinished(() => { asked.mockRestore(); });
    for (const [at, wait] of [[0, 100], [1, 149], [2, 150], [3, 400]] as const) {
      hands.state.sheets[0]!.objects.push({ id: `g${at}`, type: 'image', key: `k${at}`, x: 0, y: 0, w: 40, h: 30 } as never, { id: `h${at}`, type: 'image', key: `k${at}`, x: 0, y: 0, w: 40, h: 30, flipX: true } as never);
      hands.call('rebuildAnno');
      redrawn.mockClear();
      await answered();
      vi.advanceTimersByTime(wait);
      looks.push([told.slice(), pictures(hands), redrawn.mock.calls.length, asked.mock.calls.length]);
    }
    return looks;
  });
});

test('모르는 종류는 옛것처럼 그리지 않는다', async () => {
  expect(await sameInBoth(drawing([]), (hands) => [hands.call('buildNode', { id: 'x', type: 'star' })])).toEqual(['null']);
});

test('끌고 늘리고 돌린 결과를 옛것과 같은 값으로 적는다', async () => {
  const mix = mixer(33);
  const rounds = Array.from({ length: 60 }, () => ({
    objects: TYPES.map((type, at) => ({ ...object(mix, `o${at}`), type })),
    moves: Array.from({ length: TYPES.length }, () => ({ x: mix.pick([-40, 12.5, 700]), y: mix.pick([0, 33.4]), rotation: mix.pick([0, 0, 90, -45, 359.7]), scaleX: mix.pick([1, 1, 1.0005, 0.01, 2.5]), scaleY: mix.pick([1, 1, 0.02, 1.7]) })),
  }));
  await sameInBoth(drawing([]), (hands) => rounds.flatMap(({ objects, moves }) => {
    hands.state.sheets[0]!.objects = structuredClone(objects) as never;
    hands.call('rebuildAnno');
    nodes(hands).forEach((node, index) => {
      const { x, y, rotation, scaleX, scaleY } = moves[index]!;
      node.position({ x, y }); node.rotation(rotation); node.scale({ x: scaleX, y: scaleY });
      if (index % 3 === 0) hands.call('applyLiveTransform', node);
      hands.call('commitNode', node);
      if (index % 4 === 0) hands.call('commitNode', node);   // 늘린 것을 적은 뒤 옮기기만 한 때
    });
    return [stageJson(), exact(hands.state.sheets[0]!.objects)];
  }));
});

test('시트에서 이미 사라진 것은 옛것처럼 적지 않는다', async () => {
  await sameInBoth(drawing([{ id: 'a', type: 'rect', x: 1, y: 2, w: 30, h: 40 }]), (hands) => {
    hands.state.sheets[0]!.objects = [];
    hands.call('commitNode', nodes(hands)[0]);
    return [everything(hands)];
  });
});
