/** 제목과 날짜, 확인할 것, 합계. */
import { el, part } from '../lib/dom';
import { won, type Page } from './page';
import type { Statement } from './types';

export function drawHead(page: Page): void {
  const { root, stmt } = page;
  part(root, '[data-pse-title]').textContent = '협력사 명세서 · ' + (stmt.doc_no ? stmt.doc_no + ' · ' : '') + stmt.status_text;
  part(root, '[data-pse-meta]').textContent = metaText(stmt);
  const needs = part(root, '[data-pse-needs]');
  needs.textContent = '';
  needs.hidden = !stmt.needs.length;
  stmt.needs.forEach(function (n) { needs.appendChild(el('div', null, n)); });
  drawTotals(part(root, '[data-pse-totals]'), stmt);
}

function metaText(stmt: Statement): string {
  const meta = ['주문 ' + stmt.order_id, '일자 ' + (stmt.date || '출고일 없음')];
  if (stmt.revision_of) meta.push('수정본 — 옛 명세서 ' + stmt.revision_of + after(stmt.reason));
  if (stmt.status === 'VOID' && stmt.reason) meta.push('취소 이유: ' + stmt.reason);
  if (stmt.issued_at) meta.push('발행 ' + stmt.issued_at + after(stmt.issued_by));
  if (stmt.partner_ack_at) meta.push('협력사 확인 ' + stmt.partner_ack_at);
  return meta.join(' · ');
}

function after(text?: string): string { return text ? ' · ' + text : ''; }

function drawTotals(box: HTMLElement, stmt: Statement): void {
  box.textContent = '';
  box.appendChild(el('b', null, '합계 ' + won(stmt.total) + '원'));
  box.appendChild(el('span', null, ' · 공급가액 ' + won(stmt.supply) + ' · 세액 ' + won(stmt.vat)));
  box.appendChild(el('span', null, stmt.prev_balance != null ? ' · 전일 잔액 ' + won(stmt.prev_balance) + ' → 금일 잔액 ' + won(stmt.after_balance) : ''));
}
