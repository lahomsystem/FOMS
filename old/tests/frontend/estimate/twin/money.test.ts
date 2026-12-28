/** 견적 금액을 옛 셈과 새 셈으로 함께 내어 글자까지 견준다. 손님에게 받는 돈이라 한 자도 달라지면 안 된다. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import * as ids from '../../../../frontend/estimate/base/ids';
import * as numbers from '../../../../frontend/estimate/base/numbers';
import * as widths from '../../../../frontend/estimate/base/width-text';
import { computeEstimateMath } from '../../../../frontend/estimate/money/estimate-math';
import { computeTotals } from '../../../../frontend/estimate/money/totals';
import * as unitPrice from '../../../../frontend/estimate/money/unit-price';
import * as unitPriceView from '../../../../frontend/estimate/money/unit-price-view';
import { estimateCases, picker, PRODUCTS, savedCases, totalsCases, WIDTH_TEXTS } from './cases';
import { loadOld } from './old-script';

const old = loadOld();
const LEAST = 3000;
const numbersAndWidths = { ...numbers, ...widths };

/** JSON 으로 적으면 사라지는 값(NaN · 무한 · -0 · undefined)을 표시해 적는다. */
function written(value: unknown): string {
  return JSON.stringify(value, (_, one: unknown) => {
    if (one === undefined) return '<undefined>';
    if (typeof one !== 'number' || (Number.isFinite(one) && !Object.is(one, -0))) return one;
    return Object.is(one, -0) ? '<-0>' : `<${one}>`;
  });
}

/** 셈이 멈추면 무슨 오류로 멈췄는지 적는다. 자바스크립트가 스스로 내는 오류는 종류만 본다. */
function answer(work: () => unknown): string {
  try {
    return written(work());
  } catch (error) {
    const { name, message } = error as Error;
    return `멈춤 ${name}${name === 'Error' ? `: ${message}` : ''}`;
  }
}

/** 다른 답이 많아도 앞의 몇 개만 보여 준다. */
function expectSame(pairs: readonly { given: unknown; was: string; now: string }[], least: number): void {
  const different = pairs.filter(({ was, now }) => was !== now);
  expect({ count: different.length, first: different.slice(0, 3) }).toEqual({ count: 0, first: [] });
  expect(pairs.length).toBeGreaterThanOrEqual(least);
}

function sameFor<T>(values: readonly T[], was: (value: T) => unknown, now: (value: T) => unknown, least = values.length): void {
  expectSame(values.map((given) => ({ given, was: answer(() => was(given)), now: answer(() => now(given)) })), least);
}

afterEach(() => {
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe('견적 한 개의 금액', () => {
  it('화면에 적은 글에서 시작해 옛 셈과 같은 답이 나온다', () => {
    const before = estimateCases(old, 2000);
    const after = estimateCases(numbersAndWidths, 2000);
    const pairs = before.map((given, i) => ({
      given,
      was: answer(() => old.wdcComputeCurrentEstimateMath(given.components, PRODUCTS, given.options)),
      now: answer(() => computeEstimateMath(after[i]!.components, PRODUCTS, after[i]!.options)),
    }));
    expectSame(pairs, LEAST);
    // 멈추거나 0원인 답만 견주면 아무것도 확인하지 못한다.
    expect(pairs.filter(({ was }) => /"totalPriceCollect":[1-9]/.test(was)).length).toBeGreaterThan(LEAST / 2);
    expect(pairs.some(({ was }) => was.startsWith('멈춤 Error: 가로(mm) 형식을'))).toBe(true);
    expect(pairs.some(({ was }) => was === '멈춤 TypeError')).toBe(true);
  });

  it('단가표가 없어도 같고, 넣은 값을 고치지 않는다', () => {
    const given = estimateCases(old, 200).slice(-207);
    const untouched = written(given);
    sameFor(given, (one) => old.wdcComputeCurrentEstimateMath(one.components, null, one.options), (one) => computeEstimateMath(one.components, null, one.options));
    expect(written(given)).toBe(untouched);
  });
});

describe('견적 여러 개의 합', () => {
  it('쿠폰과 운임을 어떻게 섞어도 옛 합과 같다', () => {
    sameFor(
      totalsCases(LEAST),
      (one) => old.wdcComputeAggregateTotals(one.estimates, one.coupon, one.shipping, one.included),
      (one) => computeTotals(one.estimates, one.coupon, one.shipping, one.included),
      LEAST,
    );
  });

  it('구성품 셈에서 나온 금액을 더해도 옛 합과 같다', () => {
    const sums = estimateCases(old, 600).slice(-600, -10).map(({ components, options }) => {
      try {
        const math = computeEstimateMath(components, PRODUCTS, options);
        return { basePrice: math.basePriceCollect, additionalPrice: math.additionalPrice };
      } catch {
        return null; // 셈이 멈춘 견적은 합에 들어가지 않는다.
      }
    });
    const groups = sums.map((_, i) => sums.slice(i, i + 1 + (i % 6)));
    sameFor(groups, (one) => old.wdcComputeAggregateTotals(one, 11000, 50000, true), (one) => computeTotals(one, 11000, 50000, true));
  });
});

describe('단가 글', () => {
  it('저장된 견적에서 옛것과 같은 글을 뽑는다', () => {
    const saved = savedCases(1500);
    const { WdCalculatorUnitPriceMeta: was } = old;
    for (const products of [PRODUCTS, null]) {
      sameFor(saved, (one) => was.deriveSavedEstimateUnitSummary(one, products, old.formatNumber), (one) => unitPrice.deriveSavedEstimateUnitSummary(one, products));
    }
    const estimates = saved.flatMap((one) => (Array.isArray(one?.estimate_data?.estimates) ? one.estimate_data.estimates : []));
    sameFor(estimates, (one) => was.deriveEstimateUnitPriceSummary(one, PRODUCTS, old.formatNumber), (one) => unitPrice.deriveEstimateUnitPriceSummary(one, PRODUCTS), 1000);
    sameFor([...estimates.map((one) => one?.baseComponents), null, undefined],
      (one) => was.deriveUnitPriceSummaryFromBaseComponents(one, PRODUCTS, old.formatNumber),
      (one) => unitPrice.deriveUnitPriceSummaryFromBaseComponents(one, PRODUCTS));
  });

  it('화면에 똑같이 그린다', () => {
    const summaries = [null, { lines: [], isEmpty: true }, ...[1, 2, 4].map((n) => ({ lines: Array(n).fill('1m <b>1</b>원') as string[], isEmpty: false }))];
    const draw = (fill: typeof unitPriceView.fillElementWithLines) => (summary: (typeof summaries)[number]) =>
      [undefined, { fallbackText: '단가 없음' }].flatMap((options) => ['', 'text-muted'].map((className) => {
        const box = document.createElement('div');
        box.className = className;
        box.textContent = '앞서 있던 글';
        fill(box, summary, options);
        return [box.classList.contains('text-muted'), box.innerHTML];
      }));
    sameFor(summaries, draw(old.WdCalculatorUnitPriceMeta.fillElementWithLines), draw(unitPriceView.fillElementWithLines));
    expect(() => unitPriceView.fillElementWithLines(null, null)).not.toThrow();
  });

  it('보일지 말지를 옛것과 같은 자리에 기억한다', () => {
    const was = old.WdCalculatorUnitPriceMeta;
    for (const kept of [null, '1', '0', 'true', 'false', '']) {
      if (kept === null) window.localStorage.clear();
      else window.localStorage.setItem(was.LS_KEY, kept);
      expect(unitPriceView.isUnitPriceMetaVisible()).toBe(was.isUnitPriceMetaVisible());
    }
    for (const visible of [true, false]) {
      unitPriceView.setUnitPriceMetaVisible(visible);
      const now = window.localStorage.getItem(was.LS_KEY);
      was.setUnitPriceMetaVisible(visible);
      expect(now).toBe(window.localStorage.getItem(was.LS_KEY));
    }
  });

  it('저장소를 막아 둔 브라우저에서도 멈추지 않는다', () => {
    const blocked = { getItem: () => { throw new Error('막힘'); }, setItem: () => { throw new Error('막힘'); } };
    vi.spyOn(window, 'localStorage', 'get').mockReturnValue(blocked as unknown as Storage);
    const was = loadOld({ localStorage: blocked }).WdCalculatorUnitPriceMeta;
    unitPriceView.setUnitPriceMetaVisible(false);
    was.setUnitPriceMetaVisible(false);
    expect(unitPriceView.isUnitPriceMetaVisible()).toBe(was.isUnitPriceMetaVisible());
  });
});

describe('숫자와 가로 글', () => {
  const texts = [...WIDTH_TEXTS, '84,400원', '-5,000', '1.5', '1e3', 1e21, 'abc', NaN, Infinity, true, '…', '٣', '0'.repeat(3) + '7', '9'.repeat(400)];
  const pick = picker(99);
  const random = Array.from({ length: 600 }, () => Array.from({ length: 1 + pick([0, 1, 2, 5, 9]) }, () => pick([...'0123456789+,.()-원 '])).join(''));
  const values = [...texts, ...random];

  it.each(['parsePrice', 'formatPrice', 'ceilToTens', 'computeAutoPrice1cmFrom30cm'] as const)('%s', (name) => {
    const now = numbers[name] as (value: unknown) => unknown;
    sameFor([...values, ...Array.from({ length: 700 }, (_, i) => i * 7.5 - 90)], old[name], now);
  });

  it('formatNumber 와 옛 wdcParseAmount', () => {
    sameFor([0, -0, 0.4, 0.5, -0.5, 1234567.5, -1234.6, NaN, Infinity, 1e21], old.formatNumber, numbers.formatNumber);
    sameFor(values as string[], old.wdcParseAmount, numbers.parsePrice);
  });

  it('evalSpecWidthMm · resolveBaseWidthFromInput · formatBaseWidthDisplay', () => {
    sameFor(values, old.evalSpecWidthMm, widths.evalSpecWidthMm);
    sameFor(values, old.resolveBaseWidthFromInput, widths.resolveBaseWidthFromInput);
    const shown = values.flatMap((widthInput) => [{ widthInput, widthMm: 2400.4 }, { widthInput, widthMm: '900' }, { widthInput, widthMm: -1 }]);
    sameFor([...shown, null, undefined, {}], (one) => old.formatBaseWidthDisplay(one), (one) => widths.formatBaseWidthDisplay(one as never));
  });

  it('가로 칸 아래 글', () => {
    const show = (update: (row: Element | null) => void) => (typed: unknown) => ['', 'text-danger'].map((className) => {
      const row = document.createElement('div');
      row.innerHTML = `<input class="base-width-input"><small class="base-width-preview ${className}">앞서 있던 글</small>`;
      row.querySelector('input')!.value = String(typed);
      update(row);
      const preview = row.querySelector('small')!;
      return [preview.textContent, preview.classList.contains('text-danger')];
    });
    sameFor(values, show(old.updateBaseWidthPreview), show(widths.updateBaseWidthPreview));
    for (const row of [null, document.createElement('div')]) expect(() => widths.updateBaseWidthPreview(row)).not.toThrow();
  });
});

describe('견적 번호', () => {
  it('옛것과 같은 번호를 만들고 같게 견준다', () => {
    for (const drawn of [0, 0.5, 0.123456789, 0.999999999]) {
      vi.spyOn(Date, 'now').mockReturnValue(1700000000000);
      vi.spyOn(Math, 'random').mockReturnValue(drawn);
      expect(ids.generateEstimateId()).toBe(loadOld({ Date, Math }).generateEstimateId());
    }
    const some = [0, 1, '1', '', null, undefined, 'null', 'est_1', NaN, false];
    sameFor(some, old.normalizeId, ids.normalizeId);
    sameFor(some.flatMap((one) => some.map((other) => [one, other])), ([one, other]) => old.isSameId(one, other), ([one, other]) => ids.isSameId(one, other));
  });
});
