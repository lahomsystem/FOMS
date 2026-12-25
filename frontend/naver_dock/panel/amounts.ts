/** 줄마다의 금액과 묶음의 합계. */

import { el, formatAmount } from '../lib/dom';
import type { Row } from '../types';

interface AmountSum {
  total: number;
  /** 금액을 아는 줄과 모르는 줄의 수. */
  known: number;
  unknown: number;
}

/**
 * 본품과 거기 딸린 추가 상품의 결제액을 더한다. 사람이 본품을 바꾸면 바로 달라져야 해서 서버 값을 쓰지 않는다.
 * 금액을 모르는 줄은 0원으로 더하지 않고 따로 센다. 옵션값은 결제액에 이미 들어 있어 더하지 않는다.
 */
export function sumRows(rows: readonly Row[]): AmountSum {
  const sum: AmountSum = { total: 0, known: 0, unknown: 0 };
  for (const row of rows) {
    if (typeof row.amount === 'number') {
      sum.total += row.amount;
      sum.known += 1;
    } else {
      sum.unknown += 1;
    }
  }
  return sum;
}

/** 줄마다 금액을 붙여, 묶음의 합계가 어느 줄을 더한 것인지 알 수 있게 한다. */
export function buildAmountChip(row: Row): HTMLElement {
  if (row.amount === 0) return el('span', 'naver-dock-zero', '0원');
  if (typeof row.amount !== 'number') {
    const unknown = el('span', 'naver-dock-amt is-unknown', '금액 모름');
    unknown.title = '원본에 결제액이 없습니다 — 0원이라는 뜻이 아닙니다';
    return unknown;
  }
  return el('span', 'naver-dock-amt', formatAmount(row.amount));
}

/** 무엇을 더한 값인지 이름을 붙인 합계. 모두 모르면 0원으로 읽히지 않게 합계를 적지 않는다. */
export function buildGroupAmount(sum: AmountSum, mainRow: Row | undefined): HTMLElement | null {
  if (!sum.known && !sum.unknown) return null;
  const superseded = !!mainRow?.superseded;
  const node = el('span', 'naver-dock-grp-sub' + (sum.unknown ? ' is-partial' : '') + (superseded ? ' is-superseded' : ''));
  if (sum.known) {
    if (superseded) node.appendChild(document.createTextNode('환불됨 · '));
    node.appendChild(el('span', 'naver-dock-grp-amt', (mainRow ? '본품+옵션 ' : '옵션 합 ') + formatAmount(sum.total)));
  }
  if (sum.unknown) node.appendChild(document.createTextNode((sum.known ? ' · ' : '') + `모름 ${sum.unknown}건`));
  return node;
}
