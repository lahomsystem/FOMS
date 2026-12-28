/** 태블릿의 구성품 표. 원래 줄이 늘거나 줄면 통째로 다시 그리고, 적는 동안에는 그리지 않는다. */
import { formatNumber, numberOrZero } from '../base/numbers';
import type { BaseComponent } from '../base/types';
import { baseRows, readBaseRows } from '../form/base-row-read';
import { computeEstimateMath } from '../money/estimate-math';
import { getProducts } from '../state';
import { drawBaseRow, productLabel } from './base-row';
import { showCounts } from './figures';
import { slot, tell } from './parts';

export type BaseMode = 'select' | 'manual' | 'direct';

function priceOf(component: BaseComponent): number {
  try {
    return numberOrZero(computeEstimateMath([component], getProducts(), []).basePriceCalculate);
  } catch {
    // 가로를 적는 도중에는 셈할 수 없는 글이 지나간다. 까닭은 원래 칸의 셈이 알린다.
    return 0;
  }
}

export function refreshBasePrices(): void {
  const components = readBaseRows();
  slot('basegrid').querySelectorAll<HTMLElement>('[data-price-idx]').forEach((cell) => {
    const component = components[Number(cell.dataset.priceIdx)];
    cell.querySelector('.wdc2-price__v')!.textContent = component ? formatNumber(priceOf(component)) : '0';
  });
}

export function rebuildBaseGrid(): void {
  const grid = slot('basegrid');
  grid.textContent = '';
  grid.append(...baseRows().map(drawBaseRow));
  refreshBasePrices();
  showCounts();
}

/** 원래 줄의 방식을 바꾼다. 제품 이름을 적는 줄로 바꾸면 바로 적을 수 있게 그 칸으로 간다. */
export function setBaseMode(row: HTMLElement, mode: BaseMode, index: number): void {
  if (mode === (row.dataset.mode || 'select')) return;
  tell(row.querySelector<HTMLSelectElement>('.base-mode-select'), mode, 'change');
  rebuildBaseGrid();
  if (mode !== 'manual') return;
  window.setTimeout(() => slot('basegrid').children[index]?.querySelector<HTMLElement>('.wdc2-dname')?.focus(), 0);
}

/** 제품을 고르거나 늦게 온 제품 목록이 칸을 채우면 이름과 단가를 맞춘다. */
export function followProducts(event: Event): void {
  if (!(event.target as Element).classList.contains('base-product-select')) return;
  const lines = slot('basegrid').children;
  baseRows().forEach((row, index) => {
    const label = lines[index]?.querySelector('.wdc2-prodbtn__nm');
    if (label) label.textContent = productLabel(row);
  });
  refreshBasePrices();
}
