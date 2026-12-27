/** 저장하는 값과 불러온 값의 모양이 키 차례까지 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import type { RawState } from '../../../frontend/drawing_wizard/core/raw-types';
import { exact, mixer, type Mixer } from './mixed-values';
import { answered, openWizard, runOld, type Options } from './old-wizard';
import { runNew } from './new-wizard';

type Fn = (...args: unknown[]) => unknown;

const PLACES = [undefined, null, 0, 12.6, -3000, 5000, NaN, '30', 640];
const LABELS = ['정면·내부', '사이드뷰', '미분류', '없는 종류', null];
const RUN_LISTS = [null, [], [{ t: '가', c: '#ff0000', b: true }, { t: '나', c: '#000000', b: false }], [{ t: '가', c: '#ff0000', b: true }], 'x'];

const part = (mix: Mixer): unknown => mix.pick([null, 'x', undefined, {
  ...mix.build({ ai: LABELS, conf: [0, 1, 0.12345, 1.1, -0.1, '1'], head: ['v1.2_a-b', '', '한글', 'a'.repeat(17)], arr: [[1.4, 2, 3, 4], [1, 2, 3], [-2001, 0, 1, 1], [5001, 0, 1, 1], [0, 0, 0.5, 1], [-2000, 5000, 1, 5000], [0, 0, 5001, 1], 'x'] }),
  label: mix.pick(LABELS), src: mix.pick(['ai', 'user', 'user', 'etc']),
}]);

function object(mix: Mixer): unknown {
  return mix.pick([null, undefined, 1, 1, 1, 1, 1, 1, 1, 1]) && {
    ...mix.build({
      id: ['o-1', 'o-2', ''], rotation: [0, 90, 359.6, -90, 400, null], locked: [true, false, 1],
      x: PLACES, y: PLACES, w: PLACES, h: PLACES, text: ['', '폭 2400\n깊이 600', null, 3, '상부장'], size: [14, 20, 21, null], color: ['#ff0000', 'red', null],
      bold: [true, false, 1], align: ['center', 'left', 'right'], autoWidth: [false, true, null], runs: RUN_LISTS,
      points: [[], [1, 2], [1, 2, 3, 4], [1.5, 2.5, 3, 4, 5], [1, 2, 3, 4, 5, 6], null], stroke: ['#00ff00', 'x', null], strokeWidth: [1, 2, 3, 16, 99, null], opacity: [0.35, 1, 0, null],
      key: ['a/b.png', '', null], natural_w: [800, null], natural_h: [600, null], flipX: [true, false, 1], flipY: [true, null],
    }),
    part: part(mix),
    type: mix.pick(['text', 'text', 'image', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen', 'pen', 'star', undefined]),
  };
}

const LOGOS = [undefined, null, '', 'haud', 'none', 'benissimo', 'partner', 'orderer:3', 'other'];

const form = (mix: Mixer): unknown => mix.pick([null, undefined, 1, 1, 1, 1]) && mix.build({
  product_name: ['붙박이장', '', null], phone: [1012345678, '010-0000-0000'], drew: ['HONG', null], page_no: ['1', null, 2], logo: LOGOS, bom_row: ['1', undefined], v2_layout: ['', '{"a":1}'],
  checks: [null, {}, { d_site: true, p_etc: 1 }, { d_site: false }, { zzz: 1, d_order: 0 }], layout: [null, { top: 700 }, { cols: [1] }], cell_font: [16, 30, null], misc: ['적을 것', true, false, 0],
});

const sheet = (mix: Mixer): unknown => ({
  ...mix.build({
    id: ['s-1', 's-2', ''], name: ['붙박이장', '', null], product_index: [0, 3.4, 199, 200, -1, '1', null], attachment_id: [0, 12.5, -2, null], presets_seeded: [true, false, 1],
    calc: [null, 'x', {}, { in: { line: 'slide', W: 2400, zz: 1 }, mode: 'insert', out: '글' }, { in: { line: 'a', mods: [{}] }, mode: 'x' }, []],
    review: [null, {}, 'x', { off: ['a', 3], seen: ['b'], memo: '메모' }],
  }),
  form: form(mix),
  objects: mix.pick([null, undefined, [], mix.many(6, () => object(mix)), mix.many(6, () => object(mix))]),
});

/** 불러오는 화면의 갈래. 서버의 처음 값과 저장할 수 있는지에 따라 채우는 칸이 달라진다. */
const SCREENS: [string, Options][] = [
  ['보통 주문', { loaded: { defaults: { product_name: '처음 제품', drew: 'KIM', logo: 'haud', checks: { d_site: true, p_etc: false }, misc: '' } } }],
  ['v2 화면', { ui: 'v2', loaded: { defaults: { logo: 'orderer:9', product_name: '처음 제품' } } }],
  ['저장할 수 없는 사람', { loaded: { can_save: false, defaults: { logo: 'none' } } }],
  ['협력사 주문', { loaded: { defaults: { logo: 'partner', page_no: '3' } } }],
  ['발주사 로고', { loaded: { defaults: { logo: 'orderer:3' } } }],
];

function results(find: (name: string) => Fn): string[] {
  const mix = mixer(21);
  const run = (name: string, make: () => unknown): string => { const given = make(); const sent = structuredClone(given); return `${name} ${exact([given, find(name)(sent), sent])}`; };
  const rows = Array.from({ length: 250 }, () => [
    run('cloneForm', () => form(mix)),
    run('serializeSheet', () => { const one = sheet(mix) as { objects?: unknown[] }; return { ...one, objects: one.objects?.filter(Boolean) }; }),
    run('normalizeState', () => ({ v: 1, sheets: mix.many(3, () => sheet(mix)) })),
    run('sanitizePart', () => part(mix)),
    run('normalizeObj', () => object(mix) ?? { type: 'text' }),
  ]).flat();
  return [...rows, ...[null, undefined, {}, { sheets: null }].map((one) => `normalizeState ${exact(find('normalizeState')(one))}`)];
}

test.each(SCREENS)('%s: 불러오고 저장하는 모양이 옛것과 같다', async (_name, options) => {
  const old = await runOld(await openWizard(options));
  const before = results((name) => old.get<Fn>(name));
  await openWizard(options);
  await runNew();
  const made: Record<string, unknown> = { ...await import('../../../frontend/drawing_wizard/core/saved-shape') };
  expect(results((name) => made[name] as Fn)).toEqual(before);
});

test('불러온 도면을 그대로 저장하면 옛것과 같은 글자가 나간다', async () => {
  const mix = mixer(3);
  for (let turn = 0; turn < 12; turn += 1) {
    const state = { v: 1, updated_at: '2026-03-10T00:00:00', sheets: Array.from({ length: 1 + (turn % 3) }, () => sheet(mix)) } as RawState;
    state.sheets!.flatMap((one) => one.objects ?? []).forEach((one, index) => { if (one) one.id = `o-${index}`; });   // 겹친 id 를 떼는 일은 여기서 보지 않는다
    const options: Options = { ui: turn % 4 === 3 ? 'v2' : 'v1', loaded: { state, defaults: { logo: 'haud' } } };
    const old = await runOld(await openWizard(options));
    const before = exact([old.get('state'), old.call('serializeState')]);
    await openWizard(options);
    await runNew();
    await answered();
    const { wiz } = await import('../../../frontend/drawing_wizard/core/state');
    const { serializeState, PART_LABELS } = await import('../../../frontend/drawing_wizard/core/saved-shape');
    expect(exact([wiz.state, serializeState()])).toBe(before);
    expect(PART_LABELS).toEqual(old.get('PART_LABELS'));
  }
});
