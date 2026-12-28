/** 단가 글을 화면에 그리고, 단가를 보일지 이 브라우저에 기억한다. */

import type { UnitPriceSummary } from './unit-price';

/** 직원 브라우저에 이미 저장된 이름이라 바꾸면 고른 값이 사라진다. */
export const VISIBLE_KEY = 'foms.wdcalculator.unitPriceMetaVisible';

export function isUnitPriceMetaVisible(): boolean {
  try {
    const kept = window.localStorage.getItem(VISIBLE_KEY);
    return kept === null || kept === '1' || kept === 'true';
  } catch {
    return true; // 저장소를 막아 둔 브라우저에서는 늘 보인다.
  }
}

export function setUnitPriceMetaVisible(visible: boolean): void {
  try {
    window.localStorage.setItem(VISIBLE_KEY, visible ? '1' : '0');
  } catch {
    return; // 저장소를 막아 둔 브라우저에서는 기억만 못 한다.
  }
}

function chipOf(line: string): HTMLElement {
  const chip = document.createElement('span');
  chip.className = 'wd-unit-price-chip';
  chip.textContent = line;
  return chip;
}

export function fillElementWithLines(
  element: Element | null,
  summary: UnitPriceSummary | null,
  options: { fallbackText?: string } = {},
): void {
  if (!element) return;
  const isEmpty = !summary || summary.isEmpty;
  element.classList.toggle('text-muted', isEmpty);
  if (isEmpty) {
    element.textContent = options.fallbackText || '단가 정보 없음';
    return;
  }
  const [first = '', ...rest] = summary.lines;
  if (!rest.length) {
    element.textContent = first;
    return;
  }
  element.textContent = '';
  element.append(chipOf(first), ...rest.flatMap((line) => [' ', chipOf(line)]));
}
