/** 새 시트와 자재 자리표가 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import type { SheetObject } from '../../../frontend/drawing_wizard/core/types';
import { drawing, everything, sameInBoth } from './both-wizards';
import { mixer, type Mixer } from './mixed-values';

const UIS = ['v1', 'v2'] as const;
const BOMS = ['[SR]\n', '[EP]\n2400', '[DOOR]\n600', '[옷봉]', ' [마이다] \n1', '[SR]\n둘째'];

/** 자재표는 맨 위 줄이 비었을 때만 옮겨진다. 다른 것은 줄에 걸리기도 하고 비켜 있기도 하게 놓는다. */
function object(mix: Mixer, index: number): object {
  const isBom = mix.pick([true, true, false]);
  const spot = { x: mix.pick([0, 60.4, 300, 900, 1040, 1100]), y: mix.pick([0, 51, 52, 60, 77, 95, 300, 300, 600, 600, 600]) };
  if (isBom) return { id: `o${index}`, type: 'text', text: mix.pick(BOMS), size: mix.pick([14, 14, 20, 40, 21]), bold: mix.pick([true, false]), ...spot, ...mix.build({ rotation: [0, 0, 360, 90], locked: [false, false, false, true] }) };
  const type = mix.pick(['text', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen']);
  const points = mix.pick([[spot.x, spot.y, 400, 600], [spot.x, 500, 200, 620, 70], [spot.x], [], undefined]);
  return { id: `o${index}`, type, text: mix.pick(['메모', '특이 사항\n둘', '', '[SR] 아님', undefined]), size: 20, points, ...(points ? mix.build({ x: [0, 5], y: [0, 7] }) : spot), ...mix.build({ w: [10, 50, 300, null], h: [10, 40, 80, NaN], rotation: [0, 0, 0, 0, 45] }) };
}

test('예전 시트의 자재표를 옮길지와 옮긴 자리가 옛것과 같다', async () => {
  const mix = mixer(3);
  const sheets = Array.from({ length: 1500 }, (_, index) => ({
    id: `s${index}`, name: '시트', ...(mix.pick([true, true, true, false]) ? { form: mix.build({ bom_row: ['', '', '', '1'], v2_layout: ['', '', '', '{}'], order_list_on: ['1', '', ''] }) } : {}),
    objects: mix.pick([1, 1, 1, 1, 1, 1, 0]) ? mix.many(4, () => 0).map((_zero, at) => object(mix, at)) : undefined,
  }));
  const seen = await sameInBoth(drawing([]), (hands) => structuredClone(sheets).map((sheet) => [hands.call('moveBomRowTop', sheet), sheet]));
  const moved = seen.filter((one) => String(one).startsWith('[true')).length;
  expect(moved).toBeGreaterThan(100);
  expect(moved).toBeLessThan(1000);
});

test('옮길 자리에 다른 것이 딱 붙거나 1px 걸릴 때 옛것과 같게 가린다', async () => {
  const seen = await sameInBoth(drawing([]), (hands) => ['rect', 'ellipse', 'line', 'moved', 'text'].flatMap((kind) => Array.from({ length: 180 }, (_, index) => {
    const type = kind === 'moved' ? 'line' : kind;
    const [x, y] = index < 90 ? [970 + index, 60] : [1000, index - 80];
    const other = kind === 'moved' ? { x: 300, y: 40, points: [x - 300, y - 40, x - 280, y - 20] } : type === 'line' ? { points: [x, y, x + 20, y + 20] } : { x, y, w: 20, h: 20, text: '가', size: 14 };
    return hands.call('moveBomRowTop', { id: 's', form: {}, objects: [{ id: 'b', type: 'text', text: '[SR]', size: 20, x: 5, y: 400 }, { id: 'o', type, rotation: 0, ...other }] });
  })));
  expect(new Set(seen).size).toBe(2);
});

test.each(UIS)('%s 에서 새 시트와 자리표가 옛것과 같다', async (ui) => {
  await sameInBoth({ ui, ...drawing([]) }, (hands) => ['14', '20', '40', '99'].flatMap((size) => {
    localStorage.setItem('foms.drawingWizard.textSize', size);
    const old = { id: 's', form: {}, objects: [{ id: 'b', type: 'text', text: '[SR]', size: 20, x: 5, y: 400 }] };
    return [hands.call('seedPresetObjects'), hands.call('newSheet', '새 시트', { product_name: '붙박이장', bom_row: '' }), hands.call('newSheet', '빈 시트', null), hands.call('moveBomRowTop', old), old];
  }));
});

test('자재 글을 넣으면 놓이는 자리와 이어지는 화면이 옛것과 같다', async () => {
  await sameInBoth(drawing([]), (hands) => {
    const seen = ['SR', 'EP', '없음', 'MAIDA'].map((kind) => { hands.call('addPreset', kind); return [everything(hands), document.querySelectorAll('[contenteditable="true"]').length]; });
    const made = [['여러 줄\n글', true, false], ['조용히', false, true], ['', true, true], ['아주 긴 글'.repeat(60), false, true]].map((given) => [hands.call('insertPresetText', ...given), everything(hands)]);
    hands.state.sheets = [];
    return [...seen, ...made, hands.call('insertPresetText', '글', false, true), hands.call('insertPresetText', '글', false), everything(hands)];
  });
});

test('볼 수만 있으면 옛것처럼 자재 글을 넣지 않는다', async () => {
  const seen = await sameInBoth({ loaded: { ...drawing([]).loaded, can_save: false } }, (hands) => [hands.call('insertPresetText', '글', false), everything(hands)]);
  expect(seen[0]).toBe('null');
});

test('손대지 않은 자리표를 옛것과 같게 알아본다', async () => {
  const words = ['[SR]', '[SR]\n', '[SR]\n\n', '[SR]\n1', ' [SR]', '', undefined, '[마이다]\n'];
  const given = [null, undefined, ...words.flatMap((text) => [{ type: 'text', text }, { type: 'text', text, locked: true }, { type: 'rect', text }])] as SheetObject[];
  const seen = await sameInBoth(drawing([]), (hands) => given.map((one) => hands.call('isPresetPlaceholder', one)));
  expect(seen.filter((one) => one === 'true')).toHaveLength(3);
});
