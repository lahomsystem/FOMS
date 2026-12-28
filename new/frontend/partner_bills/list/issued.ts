/** 발행함과 옵션 채울 주문 표. */
import { el, part } from '../lib/dom';
import { cell, linkCell, row, table, won, type Order } from './rows';

export type Issued = Order & {
  id: number; doc_no: string; total: number; status: string; status_text: string;
  acked: boolean; open_questions: number; reason: string;
};

export type ToFill = Order & { stage: string; confirmed: boolean; missing: number; items: number };

function stateText(r: Issued): string {
  return r.status_text + (r.acked ? ' · 협력사 확인함' : '') + (r.open_questions ? ' · 답할 문의 ' + r.open_questions : '')
    + (r.reason ? ' · ' + r.reason : '');
}

export function drawIssued(root: HTMLElement, rows: Issued[]): void {
  const box = part(root, '[data-ps-issued]');
  box.textContent = '';
  if (!rows.length) { box.appendChild(el('p', 'text-muted small', '아직 발행한 명세서가 없습니다.')); return; }
  const t = table(['일자', '문서번호', '협력사', '고객', '합계', '상태', '']);
  rows.forEach(function (r) {
    const tr = row(t, r, r.status === 'VOID' ? 'foms-ps__void' : null);
    cell(tr, r.date);
    cell(tr, r.doc_no);
    cell(tr, r.org_name);
    cell(tr, r.customer_name);
    cell(tr, won(r.total), 'foms-ps__num');
    cell(tr, stateText(r));
    linkCell(tr, '보기', root.getAttribute('data-page') + '/' + r.id);
  });
  box.appendChild(t);
}

export function drawFill(root: HTMLElement, rows: ToFill[]): void {
  const box = part(root, '[data-ps-fill-list]');
  part(root, '[data-ps-fill]').hidden = !rows.length;
  box.textContent = '';
  if (!rows.length) return;
  const t = table(['출고일', '협력사', '고객', '단계', '비어 있는 품목', '']);
  rows.forEach(function (r) {
    const tr = row(t, r);
    cell(tr, r.date || '-');
    cell(tr, r.org_name);
    cell(tr, r.customer_name);
    cell(tr, r.stage + (r.confirmed ? ' · 도면 확정됨' : ''));
    cell(tr, r.missing + ' / ' + r.items + '개');
    linkCell(tr, '옵션 채우기', root.getAttribute('data-page') + '/orders/' + r.order_id + '/options');
  });
  box.appendChild(t);
}
