/** 값을 넣을 제품 줄과 칸을 찾는다. 주문 폼은 id 나 name 이 아니라 `.erp-item-row` 와 `data-erp` 로만 읽는다. */

import type { Main } from '../types';

type ItemRow = HTMLElement;

/** 직원에게 보일 칸 이름. 주문 폼에 적힌 글자와 같아야 한다. */
const FIELD_LABELS = new Map([
  ['spec_width', 'W(가로·총폭)'],
  ['product_name', '제품명'],
  ['color', '색상'],
  ['handle', '손잡이'],
]);

export function fieldLabel(target: string): string {
  return FIELD_LABELS.get(target) ?? target;
}

/** 새 제품의 색상과 손잡이에는 '상담'이 미리 적혀 있다. 이것도 빈칸으로 봐야 늘 물어보지 않는다. */
export function isBlank(value: string): boolean {
  const text = value.trim();
  return text === '' || text === '상담';
}

export function itemLabel(itemRow: ItemRow): string {
  const text = (itemRow.dataset.itemIndex ?? itemRow.dataset.itemIdx ?? '').trim();
  const index = text === '' ? NaN : Number(text);
  return Number.isFinite(index) ? `항목 ${Math.floor(index) + 1}` : '항목';
}

/**
 * 마지막에 만진 제품, 펼쳐 놓은 제품, 보이는 첫 제품 차례로 고른다.
 * 제품 목록에서 다른 제품을 골라도 커서는 앞 제품에 남으므로, 마지막에 만진 제품이라도 가려져 있으면 쓰지 않는다.
 */
export function pickItemRow(rows: readonly ItemRow[], lastRow: ItemRow | null): ItemRow | null {
  const visible = rows.filter((row) => !row.classList.contains('erp-item-row--md-hidden'));
  if (lastRow && visible.includes(lastRow)) return lastRow;
  return visible.find((row) => row.classList.contains('is-open')) ?? visible[0] ?? rows[0] ?? null;
}

export function specRowCount(itemRow: ItemRow): number {
  return itemRow.querySelectorAll('.erp-spec-row').length;
}

/** 총폭은 첫 규격 줄의 W 칸에 넣는다. 주문 요약과 규격 계산기도 첫 줄을 그 제품의 폭으로 읽는다. */
export function fieldFor(itemRow: ItemRow, target: string): HTMLInputElement | null {
  const selector = target === 'spec_width' ? '.erp-spec-row [data-erp="spec_width"][data-spec-row]' : `[data-erp="${target}"]`;
  return itemRow.querySelector<HTMLInputElement>(selector);
}

export function itemRows(root: ParentNode): ItemRow[] {
  return Array.from(root.querySelectorAll<ItemRow>('.erp-item-row'));
}

/** 본품을 주문 폼의 제품 차례로 늘어놓는다. 이름이 같은 제품을 찾지 못한 본품은 뒤에 원래 차례대로 둔다. */
export function mainsInItemOrder(root: ParentNode, mains: readonly Main[]): Main[] {
  const names = itemRows(root).map((row) => (row.querySelector<HTMLInputElement>('[data-erp="product_name"]')?.value || '').trim());
  const used = new Set<number>();
  const ranked = mains.map((main, index) => {
    const label = String(main.label || '').trim();
    const found = names.findIndex((name, at) => !used.has(at) && name !== '' && name === label);
    if (found >= 0) used.add(found);
    return { main, at: found >= 0 ? found : names.length + index };
  });
  return ranked.sort((a, b) => a.at - b.at).map((entry) => entry.main);
}
