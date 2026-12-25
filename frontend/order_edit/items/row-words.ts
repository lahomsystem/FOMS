/** 품목 줄에서 규격과 값과 상태를 읽는다. */
import { erpFormatMoneyKRW } from '../shared/amount-text';

export function rowSpecText(row: Element | null) {
  if (!row) return '';
  const firstSpec = row.querySelector('.erp-spec-row');
  if (!firstSpec) return '';
  const w = String(firstSpec.querySelector<HTMLInputElement>('[data-erp="spec_width"]')?.value || '').trim();
  const d = String(firstSpec.querySelector<HTMLInputElement>('[data-erp="spec_depth"]')?.value || '').trim();
  const h = String(firstSpec.querySelector<HTMLInputElement>('[data-erp="spec_height"]')?.value || '').trim();
  return [w, d, h].filter(Boolean).join('×');
}

export function rowPriceText(row: Element | null) {
  if (!row) return '';
  const digits = String(row.querySelector<HTMLInputElement>('[data-erp="price"]')?.value || '').replace(/[^0-9]/g, '');
  if (!digits) return '';
  return typeof erpFormatMoneyKRW === 'function'
    ? erpFormatMoneyKRW(parseInt(digits, 10))
    : digits + '원';
}

export function rowStatus(row: Element | null) {
  if (!row) return 'empty';
  const name = String(row.querySelector<HTMLInputElement>('[data-erp="product_name"]')?.value || '').trim();
  const price = String(row.querySelector<HTMLInputElement>('[data-erp="price"]')?.value || '').replace(/[^0-9]/g, '');
  const w = String(row.querySelector<HTMLInputElement>('[data-erp="spec_width"]')?.value || '').trim();
  if (!name) return 'empty';
  if (name && price && w) return 'done';
  return 'partial';
}

export function rowIsEmpty(row: Element | null) {
  if (!row) return true;
  const name = String(row.querySelector<HTMLInputElement>('[data-erp="product_name"]')?.value || '').trim();
  if (name) return false;
  if (rowSpecText(row)) return false;
  const price = String(row.querySelector<HTMLInputElement>('[data-erp="price"]')?.value || '').replace(/[^0-9]/g, '');
  return !price;
}

export function emptyStateHtml() {
  return (
    '<div class="item-rail__empty" role="presentation">' +
    '<div class="item-rail__empty-icon" aria-hidden="true"><i class="fas fa-couch"></i></div>' +
    '<p class="item-rail__empty-title">첫 항목을 입력하세요</p>' +
    '<p class="item-rail__empty-hint">오른쪽에서 제품명·규격을 입력하거나<br>상단 <strong>+ 항목</strong>으로 추가합니다</p>' +
    '</div>'
  );
}

export function pipClass(status: string) {
  if (status === 'done') return 'status-pip--done';
  if (status === 'partial') return 'status-pip--partial';
  return 'status-pip--empty';
}

export function escapeHtml(text: unknown) {
  const div = document.createElement('div');
  div.textContent = text == null ? '' : String(text);
  return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
