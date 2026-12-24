import { expect, it } from 'vitest';
import { press, textsOf } from '../support/screen';
import { BRAND, openProducts, OTHER, sales } from './products-screen';

const ranked = (shell: HTMLElement): string[] => textsOf(shell, '[data-products-fam]');

it('건수순에서 건수가 같은 제품군은 예상 매출이 큰 것이 앞서고, 제품이 아닌 것은 순위 없이 맨 아래에 온다', async () => {
  const period = { A: sales(1000, 3), EXTRA: sales(9000, 9), B: sales(3000, 3), C: sales(500, 5), D: sales(2000, 3) };
  const { shell } = await openProducts({ period });
  expect(ranked(shell)).toEqual(['1시험제품 B', '2시험제품 D', '3시험제품 A', '4시험제품 C', '시험제품 EXTRA']);

  await press(shell, '[data-products-sort="orders"]');
  expect(ranked(shell)).toEqual(['1시험제품 C', '2시험제품 B', '3시험제품 D', '4시험제품 A', '시험제품 EXTRA']);
});

it.each([
  ['18% 면 네이버라고 적는다', 180, `${BRAND} 40%`, '네이버 (18%)'],
  ['18% 에 못 미치면 몫만 적는다', 179, `${BRAND} 40%`, '(18%)'],
  ['7% 면 몫만 적는다', 70, `${BRAND} 40%`, '(7%)'],
  ['7% 에 못 미치면 브랜드 몫 뒤에 적는다', 69, `${BRAND} 40% (네이버 7%)`, ''],
  ['1% 에 못 미치면 1% 미만이라고 적는다', 9, `${BRAND} 40% (네이버 1% 미만)`, ''],
])('채널 막대에서 네이버 몫이 전체의 %s', async (_when, naver, brandText, naverText) => {
  const { shell } = await openProducts({ period: { A: sales(1000, 1, 400, naver) } });

  // 첫 줄은 전체, 둘째 줄이 제품군이다.
  const line = '[data-products-channels] > :nth-child(2)';
  expect(textsOf(shell, `${line} .s-pr-chseg-own`)).toEqual([brandText]);
  expect(textsOf(shell, `${line} .s-pr-chseg-inner`)).toEqual([naverText]);
  expect(textsOf(shell, `${line} .s-pr-chseg`)[0]).toBe(`${OTHER} 60%`);
});

const SERIES = {
  TOP1: { expected: 900, actual: 900 }, TOP2: { expected: 800, actual: 800 }, TOP3: { expected: 700, actual: 700 },
  TOP4: { expected: 600, actual: 600 }, TOP5: { expected: 500, actual: 500 },
  SMALL: { expected: 10, actual: 10 }, BIGGER: { expected: 30, actual: 0 }, ONLY_ACTUAL: { expected: 0, actual: 5 },
  NOTHING: { expected: 0, actual: 0 },
  FREE_DONE: { expected: 0, actual: 0, actual_items: 1 }, FREE_PLANNED: { expected: 0, actual: 0, expected_items: 1 },
};

it('기타 시리즈는 예상 매출이 큰 차례로 적고, 매출도 지금 기준의 수량도 없는 줄은 뺀다', async () => {
  const period = { A: { ...sales(3545), series: SERIES } };
  const series = Object.keys(SERIES).map((code) => ({ code, label: `시험시리즈 ${code}` }));
  const { shell } = await openProducts({ period, series });
  const others = () => textsOf(shell, '[data-products-series-table] .s-pr-dt-sub td:first-child');

  expect(others()).toEqual(['BIGGER', 'SMALL', 'ONLY_ACTUAL', 'FREE_DONE'].map((code) => `시험시리즈 ${code}`));

  await press(shell, '[data-products-se="expected"]');
  expect(others()).toEqual(['BIGGER', 'SMALL', 'ONLY_ACTUAL', 'FREE_PLANNED'].map((code) => `시험시리즈 ${code}`));
});
