/** 자재표 셈 · 자재표 읽기 · 맞춰 보기를 옛것과 견준다. */
import { expect, test } from 'vitest';
import type * as Calc from '../../../frontend/drawing_wizard/bom/calc';
import type * as Compare from '../../../frontend/drawing_wizard/bom/compare';
import type { BomRules } from '../../../frontend/drawing_wizard/bom/rules';
import type { CalcInputs } from '../../../frontend/drawing_wizard/core/types';
import { runOldFile } from '../drawing_detail/document';
import { exact, mixer } from './mixed-values';

type Functions = typeof Calc & typeof Compare;

/** 돌려준 것을 옛것과 견주고 글로 적어 돌려준다. */
async function both(act: (calc: Functions) => unknown[]): Promise<string[]> {
  Reflect.deleteProperty(window, 'FomsBomCalc');
  runOldFile('drawing/bom-calc');
  const old = act(Reflect.get(window, 'FomsBomCalc') as Functions).map(exact);
  const now = act({ ...await import('../../../frontend/drawing_wizard/bom/calc'), ...await import('../../../frontend/drawing_wizard/bom/compare') }).map(exact);
  expect(now).toEqual(old);
  return now;
}

const RULES: BomRules = {
  door_gap_phoenix_pair: 34, door_gap_phoenix_single: 30, door_gap_other_pair: 8, door_gap_other_single: 4,
  door_std_heights: [1960, 2060, 2160, 2260, 2360], door_ceiling_margin: 90, nomold_cut: 45, nomold_step: 5, rod_cut: 35,
  maida_w_cut: 5, maida_h_cut: 15, drawer_zone: 753, sr_small_gap: 55, sr_small_value: 60, sr_minus: 30, sr_step: 10, sheet_len: 2440, ep_plus_hinged: 10,
};
/** 도면팀이 고친 규칙. */
const OTHER_RULES: BomRules = { ...RULES, door_gap_phoenix_pair: 41, door_std_heights: [1900, 2100], nomold_step: 7, maida_h_cut: 11, sr_small_gap: 20, sr_step: 15, sheet_len: 1830, ep_plus_hinged: 0 };

const roll = mixer(23);
const MODULE = { w: [0, 450, 600, 800, 900, 1000, 1001], doors: [0, 1, 2, 2, 3], drawers: [0, 0, 1, 3, 4], rods: [0, 1, 2] };
const INPUTS = {
  line: ['mold', 'nomold', 'slide', 'other'], handle: ['phoenix', 'other'], nomold: ['ceiling', 'std'],
  W: [0, 2440, 2441, 3660], D: [0, 600, 650], H: [0, 1800, 2050, 2215, 2300, 2301, 2450], zone: [0, 600, 753, 900], door_h: [0, 0, 0, 2000, 2245, 2300],
  ep: [0, 1, 2], sr_l: [0, 80], sr_r: [0, 80, 61],
};
/** 빠진 칸이 없는 입력값. */
function inputs(): CalcInputs {
  const full = Object.fromEntries(Object.entries(INPUTS).map(([key, from]) => [key, roll.pick<string | number>(from)]));
  const mods = roll.many(5, () => Object.fromEntries(Object.entries(MODULE).map(([key, from]) => [key, roll.pick(from)])));
  return { ...full, mods } as unknown as CalcInputs;
}

test('자재표 셈은 줄 차례와 셈한 까닭까지 같다', async () => {
  const cases = Array.from({ length: 3000 }, (_, at) => ({ s: inputs(), r: at % 3 ? RULES : OTHER_RULES }));
  const seen = await both(({ calc, toText }) => [
    ...cases.map(({ s, r }) => { const lines = calc(s, r); return [lines, toText(lines)]; }),
    calc(null, RULES), calc(cases[0]!.s, null), toText(null),
  ]);
  expect(new Set(seen).size).toBeGreaterThan(2500);
  ['[SR]', '[EP]', '[DOOR]', '[옷봉]', '[마이다]', '피닉스바', '위 틈', '단위 올림', '단위 내림', '냉장고장·그 밖은 추정', '직접 넣은 값', '서랍 칸'].forEach((word) => {
    expect(seen.some((one) => one.includes(word)), word).toBe(true);
  });
});

test('저장하는 계산은 칸 차례까지 같고 서버의 한도를 넘지 않는다', async () => {
  const broken = ['', null, undefined, 7, 'x', [], {}, -3, 2.5, '12', 99999, Infinity];
  const loose = (): Record<string, unknown> => roll.build({ ...Object.fromEntries(Object.entries(INPUTS).map(([key, from]) => [key, [...from, ...broken]])), ...{ 더한칸: [1] } });
  const cases = Array.from({ length: 1500 }, () => roll.build({
    out: ['', '[SR]\n60*2440=2', '가'.repeat(1200), 'a'.repeat(2500), 3], rules: ['d1', 's12', '규칙', '', 's'.repeat(17), 5], mode: ['shadow', 'insert', 'x', null],
    in: [{ ...loose(), mods: roll.many(4, () => roll.pick([null, 3, roll.build({ w: broken, doors: [1, ...broken], drawers: broken, rods: broken, x: [1] })])) }, null, 'x', []], 더한칸: [1],
  }));
  const many = { in: { mods: Array.from({ length: 30 }, () => ({ w: 1000, doors: 2, drawers: 3, rods: 1 })) } };
  const seen = await both(({ sanitize }) => [
    ...[...cases, many, { ...many, out: '가'.repeat(900), rules: 's1' }, { ...many, out: '가'.repeat(1300) }].map((one) => sanitize(one)), ...[null, undefined, 3, 'x', []].map((one) => sanitize(one)),
  ]);
  expect(seen.some((one) => one.includes('"out"'))).toBe(true);
  expect(seen.every((one) => new TextEncoder().encode(one).length <= 4000)).toBe(true);
});

test('제품 이름과 규격으로 처음 값을 채운다', async () => {
  const names = ['피닉스 슬라이딩 붙박이장', '무몰딩 붙박이장', '몰딩 피닉스', '냉장고장', '주방 상부', '키큰장', '싱크대', '신발장', '', undefined];
  const specs = ['3660×600×2300', '3660 x 600 * 2300', '크기 1200X65X200 외', '3660*600', '12*34*56', '', null, undefined];
  await both(({ emptyInputs, parseSpec, guessLine, guessHandle }) => [
    ...names.flatMap((name) => [guessLine(name), guessHandle(name), emptyInputs(RULES, { name, spec: '3660×600×2300' })]),
    ...specs.map((spec) => [parseSpec(spec), emptyInputs(null, { spec: spec as string })]), emptyInputs(RULES, null),
  ]);
});

/** 사람이 친 것처럼 흐트러뜨린 줄. */
const TYPED = [
  '[SR]', '[ EP ]', '[door]', '[도어]', '[스라] 60*2440=2', '[옷봉]', '[마이다]', '[보조 목]', '[문 짝]90*90=1', '60*2440=2', '60＊2440＝2', '483 x 2160 = 6', '483×2260:6', '483+2160=5', '965=3', '965 : 3개',
  'ㄴ피닉스바 3EA', 'L 피닉스바 2 ea', 'ㄴ손잡이', '보조목 12', '보조목 = 4개', '', '  ', '메모', '5*5=1', '12345*3=2', '495*236=4', '70*2440=1', '610*2440=2',
];

test('사람이 친 자재표를 읽는다', async () => {
  const texts = Array.from({ length: 1200 }, () => roll.many(3, () => roll.pick([null, undefined, '', ...Array.from({ length: 9 }, () => roll.many(7, () => roll.pick(TYPED)).join(roll.pick(['\n', '\r\n'])))])));
  const seen = await both(({ parseBom }) => [...texts, null].map((one) => { const rows = parseBom(one); return [rows, rows.orphans]; }));
  expect(new Set(seen).size).toBeGreaterThan(400);
});

test('계산과 시트를 맞춰 보면 짝과 글이 같다', async () => {
  const off = [0, 0, 0, 0, 5, -5, 20, 21, -21, 100, 101, -100, 200, 201];
  const nudge = (line: string): string => line.replace(/^(\d+)(?:\*(\d+))?=(\d+)$/, (_all, a: string, b: string | undefined, q: string) => {
    const [da, db] = roll.pick([[0, roll.pick(off)], [roll.pick(off), 0], [7, 7]]) as [number, number];
    return `${Number(a) + da}${b ? `*${Number(b) + db}` : ''}=${Number(q) + roll.pick([0, 0, 0, 1])}`;
  }).replace(/(\d+)EA$/, (all) => roll.pick([all, all, '9EA']));
  const { calc, toText } = await import('../../../frontend/drawing_wizard/bom/calc');
  const cases = Array.from({ length: 2500 }, () => {
    const lines = calc(inputs(), RULES);
    const typed = toText(lines).split('\n').filter(() => roll.pick([true, true, true, false])).flatMap((line) => (roll.pick([1, 1, 1, 2]) === 2 ? [line.replace(/=\d+$/, '=9'), line] : [nudge(line)]));
    return { lines, text: [...typed, ...roll.many(2, () => roll.pick(TYPED))].join('\n') };
  });
  const seen = await both(({ compare, parseBom }) => [
    ...cases.map(({ lines, text }) => compare(lines, parseBom([text]))),
    ...cases.slice(0, 400).map(({ lines, text }) => compare(parseBom([toText(lines) + '\n보조목 3']), parseBom([text]))),
    compare(null, []),
  ]);
  ['"ok"', '여유 +', '짧음 ', '수량 다름', '너비 ', '높이 +', '높이 -', '길이 ', '폭 ', '아직 안 침', '시트에 없음', '계산에 없음', '보조목은', '시트 9EA'].forEach((word) => {
    expect(seen.some((one) => one.includes(word)), word).toBe(true);
  });
});
