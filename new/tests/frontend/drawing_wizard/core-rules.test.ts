/** 좌표 · 크기 · 색을 다듬는 함수가 옛것과 같은 값을 주는지 본다. */
import { expect, test } from 'vitest';
import { exact, mixer } from './mixed-values';
import { openWizard, runOld } from './old-wizard';

const NUMBERS = [undefined, null, NaN, Infinity, -Infinity, -0, 0, 0.0004, 0.35, 0.99996, 1, 1.5, 2, 3, 3.2, 4, 12, 14, 16.5, 20, 24, 25, 40, 359.6, 360, 725, -90, -2000.6, 3000.4, 4001, '20', '', true, {}, []];
const TEXTS = [undefined, null, '', '#000000', '#aBcDeF', '#abc', '#0000000', 'red', 7, 'rect', 'ellipse', 'arrow', 'line', 'pen', 'text', 'image'];
const POINTS = [undefined, null, 'x', [], [1], [1.4, 2.6], [1, 2, 3], [1, 2, 3, 4], [1, 2, 3, 4, 5], ['1', NaN, null, 9999], [-5000, 5000, 0.5, -0.5], Array.from({ length: 405 }, (_, i) => i * 13.7)];
const cols = [123, 211, 310, 399, 728, 820, 1227, 1330];

const CASES: Record<string, unknown[][]> = {
  clamp: [[5, 0, 3], [-5, 0, 3], [1, 0, 3], [NaN, 0, 3], [2, 3, 1]],
  num: NUMBERS.flatMap((one) => [[one], [one, 7], [one, NaN]]),
  sizeOrDefault: NUMBERS.map((one) => [one]),
  colorOrDefault: TEXTS.map((one) => [one]),
  strokeOrDefault: NUMBERS.map((one) => [one]),
  clampCoord: NUMBERS.map((one) => [one]),
  clampDim: NUMBERS.map((one) => [one]),
  normalizeRotation: NUMBERS.map((one) => [one]),
  normalizePoints: POINTS.map((one) => [one]),
  isShapeType: TEXTS.map((one) => [one]),
  isStrokeType: TEXTS.map((one) => [one]),
  isFiniteNum: NUMBERS.map((one) => [one]),
  penWidthOrDefault: NUMBERS.map((one) => [one]),
  penOpacityOrNull: NUMBERS.map((one) => [one]),
  normalizePenPoints: POINTS.map((one) => [one]),
  shiftPoints: POINTS.map((one) => [one, 3, -4]),
  sanitizeCellFont: NUMBERS.map((one) => [one]),
  sanitizeLayout: layouts(),
  rid: [['o-'], ['s-'], ['']],
  newObjId: [[], []],
};

/** 표의 줄 자리. 기본 자리에서 조금씩 옮겨 한도의 안쪽과 바깥쪽을 고루 만든다. */
function layouts(): unknown[][] {
  const mix = mixer(11);
  const near = (from: number[]): unknown => mix.pick([from, from.map((at) => at + mix.pick([-70, -60, -1.4, 0, 0.6, 20, 60, 86, 87])), from.slice(1), [...from, 990], [...from].reverse(), from.map(String), null]);
  const made = Array.from({ length: 1500 }, () => mix.build({
    cols: [near(cols), near(cols)],
    addr: [89, 89.5, 63, 64, 280, 286, 287, 288, 371, '89', null, NaN],
    rows: [near([924, 949, 974]), near([924, 942, 960]), near([924, 941, 960]), near([700, 800, 982]), near([700, 800, 983])],
    top: [119, 120, 681, 682, 683, 700.5, 899, 906, 907, 940, 941, '899', null],
  }));
  return [undefined, null, 'x', 3, [], {}, ...made].map((one) => [one]);
}

type Fn = (...args: unknown[]) => unknown;

function results(find: (name: string) => Fn): Record<string, string[]> {
  return Object.fromEntries(Object.entries(CASES).map(([name, list]) => [
    name, list.map((args) => { const given = structuredClone(args); return exact([args, find(name)(...given), given]); }),
  ]));
}

test('다듬는 함수가 모두 옛것과 같은 값을 준다', async () => {
  const old = await runOld(await openWizard(), { start: false });
  const before = results((name) => old.get<Fn>(name));
  await openWizard();
  const rules: Record<string, unknown> = { ...await import('../../../frontend/drawing_wizard/core/rules') };
  const after = results((name) => rules[name] as Fn);
  expect(after).toEqual(before);
  expect(new Set(before.sanitizeLayout).size).toBeGreaterThan(500);
});

test('마지막으로 고른 글자 크기를 이 컴퓨터에 적고 읽는다', async () => {
  const KEY = 'foms.drawingWizard.textSize';
  const tryAll = (save: (size: number) => void, load: () => number): unknown[] => [
    ...[14, 21, 40, NaN].map((size) => { save(size); return [localStorage.getItem(KEY), load()]; }),
    ...['28', '28px', '29', 'x', ''].map((text) => { localStorage.setItem(KEY, text); return load(); }),
  ];
  const old = await runOld(await openWizard(), { start: false });
  const before = tryAll(old.get('savePreferredTextSize'), old.get('loadPreferredTextSize'));
  await openWizard();
  const rules = await import('../../../frontend/drawing_wizard/core/rules');
  expect(tryAll(rules.savePreferredTextSize, rules.loadPreferredTextSize)).toEqual(before);
  expect(before[0]).toEqual(['14', 14]);
});
