/** 본품과 길이추가를 더한 총폭. 길이를 읽어 내는 일은 서버가 하고, 여기서는 더하기만 한다. */

import type { Dock } from '../dock';
import { button, el } from '../lib/dom';
import type { Row, WidthHint } from '../types';

function widthTerm(unitMm: number, quantity: number): string {
  return `${unitMm.toLocaleString('ko-KR')}mm × ${quantity}`;
}

/** 본품과 사양이 다른 추가 상품. 몰딩과 무몰딩을 섞어 주문하는 일이 있어 사람이 봐야 한다. */
function mismatchLines(mainAxes: Record<string, string>, addonAxes: Record<string, string>): string[] {
  return Object.keys(mainAxes)
    .filter((axis) => addonAxes[axis] && addonAxes[axis] !== mainAxes[axis])
    .map((axis) => `${axis}: 본품 ${mainAxes[axis]} · 추가 ${addonAxes[axis]}`);
}

/** 사람이 추가 상품의 본품을 바꾸면 총폭도 바로 바뀌도록, 지금 묶인 줄로 다시 센다. 본품의 길이를 모르면 null 이다. */
function computeWidthHint(rows: readonly Row[], mainRow: Row): WidthHint | null {
  if (typeof mainRow.width_unit_mm !== 'number' || !mainRow.width_unit_mm) return null;
  const parts = [{ label: mainRow.width_label || '본품', unit_mm: mainRow.width_unit_mm, quantity: mainRow.quantity || 1 }];
  const mismatch = new Set<string>();
  for (const row of rows) {
    if (row === mainRow || row.role !== 'addon') continue;
    if (typeof row.width_unit_mm !== 'number' || !row.width_unit_mm) continue; // 길이추가가 아닌 것은 폭과 상관없다
    parts.push({ label: row.width_label || '길이추가', unit_mm: row.width_unit_mm, quantity: row.quantity || 1 });
    for (const line of mismatchLines(mainRow.width_axes || {}, row.width_axes || {})) mismatch.add(line);
  }
  return {
    total_mm: parts.reduce((total, part) => total + part.unit_mm * part.quantity, 0),
    formula: parts.map((part) => widthTerm(part.unit_mm, part.quantity)).join(' + '),
    parts,
    mismatch: [...mismatch],
  };
}

/** 줄마다의 길이가 없는 답이면 서버가 세어 둔 총폭을 그대로 쓴다. */
export function widthHintFor(dock: Dock, groupKey: string | null, rows: readonly Row[], mainRow: Row | undefined): WidthHint | null {
  if (mainRow && 'width_unit_mm' in mainRow) return computeWidthHint(rows, mainRow);
  return (groupKey !== null && dock.widthHints[groupKey]) || null;
}

export function buildWidthHint(hint: WidthHint): HTMLElement {
  const box = el('div', 'naver-dock-width');
  const head = el('div', 'naver-dock-width-hd');
  head.appendChild(el('span', '', `총폭 ${hint.total_mm.toLocaleString('ko-KR')}mm`));
  const copy = button('naver-dock-copy', `⤵ ${hint.total_mm}`);
  copy.setAttribute('data-naver-dock-copy', String(hint.total_mm));
  // 옵션의 '사이즈'는 한 짝의 폭이라 총폭 칸에 넣지 않는다. 총폭 칸에 넣는 것은 이 단추뿐이다.
  copy.setAttribute('data-naver-dock-target', 'spec_width');
  head.appendChild(copy);
  box.appendChild(head);
  box.appendChild(el('div', 'naver-dock-width-formula', hint.formula));
  for (const line of hint.mismatch || []) box.appendChild(el('div', 'naver-dock-width-warn', `⚠ 사양 불일치 — ${line}`));
  return box;
}
