/** 달 표와 해 표가 함께 쓰는 칸. */

import { add, chip, make } from '../dom';
import type { TaxType } from '../types';
import { TAX_CHIPS, TAX_LABELS, units, won } from '../words';
import type { Amount } from '../words';
import { numberOr0 } from './people';

const GROUP_NOTES: Readonly<Record<TaxType, string>> = {
  WITHHOLD_3_3: '합계에서 3.3%를 뺀 금액을 지급합니다',
  VAT_10: '합계(시공비 · 5자 채움 · 운임 · 추가 모두)에 부가세 10%를 더한 금액을 받습니다',
  NONE: '세금 없이 합계를 그대로 드립니다',
  UNSET: '지급 방식을 정해야 실지급액을 셀 수 있습니다',
};
const PILLS: Readonly<Partial<Record<TaxType, string>>> = { WITHHOLD_3_3: 's-ip-pill--pt33', VAT_10: 's-ip-pill--tax' };

export function unitsText(value: Amount): string {
  return value === null || value === undefined ? '—' : `${units(value)}자`;
}

export function numberCell(text: string): HTMLTableCellElement {
  return make('td', 's-ops-num', text);
}

export function boldCell(text: string): HTMLTableCellElement {
  return add(make('td', 's-ops-num'), make('b', '', text));
}

/** 추가 금액. 지난달 조정이 있으면 아래에 작게 적는다. */
export function extrasCell(extras: Amount, adjustment: Amount): HTMLTableCellElement {
  return add(numberCell(won(extras)), numberOr0(adjustment) ? make('span', 's-ip-small', `조정 ${won(adjustment)}`) : null);
}

export function taxPill(type: TaxType): HTMLSpanElement {
  const pill = PILLS[type];
  if (pill) return make('span', `s-ip-pill ${pill}`, TAX_CHIPS[type]);
  return chip(TAX_CHIPS[type], type === 'UNSET' ? 'warn' : 'info');
}

/** 묶음의 머리. `progress` 에는 확인 끝이 몇 명인지 적는다. */
export function groupHead(type: TaxType, people: number, columns: number, progress = ''): HTMLTableRowElement {
  const head = make('td', '', `${TAX_LABELS[type]} (${people}명)`);
  head.colSpan = columns;
  return add(make('tr', 's-ip-ghead'), add(head, make('span', 's-ip-gsub', GROUP_NOTES[type] + progress)));
}

export const subtotalLabel = (type: TaxType, people: number): string => `${TAX_LABELS[type]} 소계 (${people}명)`;

export function emptyRow(text: string, columns: number): HTMLTableRowElement {
  const cell = make('td', 's-empty', text);
  cell.colSpan = columns;
  return add(make('tr'), cell);
}
