/** 표 위의 거래구분 합계: 거래구분마다 수수료 합과 비율 셋(건수 · 출고가 · 수수료)을 화면이 가진 줄로 센다. */

import { find, make } from '../lib/dom';
import { won } from './format';
import type { Row, Tab } from './state';
import { DEAL_LABELS } from './words';

/** 거래구분마다의 색 클래스. */
const DEALS: Record<string, string> = {
  LAHOM: 's-cm-mix--LAHOM', HAUD: 's-cm-mix--HAUD', PERSONAL: 's-cm-mix--PERSONAL', MANUAL: 's-cm-mix--MANUAL', // noqa: FOMS1 — 거래구분 코드는 서버가 주는 값
};

interface Sum {
  count: number;
  price: number;
  fee: number;
  wait: number;
}

const zero = (): Sum => ({ count: 0, price: 0, fee: 0, wait: 0 });
const percent = (part: number, whole: number): number => (whole > 0 ? Math.round((part / whole) * 100) : 0);

/** 수수료는 합계 줄과 같이 확정된 줄만 더한다. 모르는 거래구분은 어디에도 넣지 않는다. */
function summarize(rows: readonly Row[]): { sums: Map<string, Sum>; all: Sum } {
  const sums = new Map(Object.keys(DEALS).map((key) => [key, zero()]));
  const all = { ...zero(), count: rows.length };
  for (const row of rows) {
    const sum = sums.get(row.deal_type ?? '');
    if (!sum) continue;
    const price = Number(row.shipping_price) || 0;
    const fee = row.state === 'DONE' ? Number(row.commission) || 0 : 0;
    sum.count += 1;
    sum.price += price;
    sum.fee += fee;
    if (row.state === 'WAIT_RATE' || row.state === 'WAIT_COST') sum.wait += 1;
    all.price += price;
    all.fee += fee;
  }
  return { sums, all };
}

function cellOf(key: string, sum: Sum, all: Sum): HTMLDivElement {
  const head = make('small', '', [
    make('i', `s-cm-mix-dot ${DEALS[key]}`),
    document.createTextNode(String(DEAL_LABELS[key])),
  ]);
  const sub = make('span', 's-cm-mix-sub', `건수 ${sum.count}건 ${percent(sum.count, all.count)}% · 출고가 ${
    percent(sum.price, all.price)}% · 수수료 ${percent(sum.fee, all.fee)}%`);
  if (sum.wait) sub.append(make('em', '', ` · 미정 ${sum.wait}건`));
  return make('div', 's-cm-mix-cell', [head, make('b', '', `${won(sum.fee)}원`), sub]);
}

export function renderMix(tab: Tab): void {
  const host = find(tab.root, '[data-settlement-cm-mix]');
  if (!host) return;
  const rows = tab.state.rows;
  host.textContent = '';
  host.hidden = !rows.length;
  if (!rows.length) return;
  const { sums, all } = summarize(rows);
  const bar = make('div', 's-cm-mix-bar');
  const cells = make('div', 's-cm-mix-cells');
  for (const [key, sum] of sums) {
    const segment = make('span', `s-cm-mix-seg ${DEALS[key]}`);
    segment.style.flexGrow = String(sum.price);
    if (sum.price > 0) bar.append(segment);
    cells.append(cellOf(key, sum, all));
  }
  host.append(bar, cells);
}
