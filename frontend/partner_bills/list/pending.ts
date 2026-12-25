/** 발행 대기 표. 출고일이 가까운 차례로 묶어 보이고, 초안을 만들어 명세서 화면으로 간다. */
import { button, el, part } from '../lib/dom';
import { call } from '../lib/request';
import { cell, row, table, won, type Order } from './rows';
import { status } from './status';

export type Pending = Order & {
  bucket: string; products: number; total: number | null; complete: boolean; custom_open: number;
  revision: boolean; needs?: string[]; draft_id: number | null;
};

const BUCKETS = [['soon', '내일까지 출고'], ['later', '다음 출고'], ['none', '출고일 없음']] as const;

function stateCell(tr: HTMLElement, r: Pending): void {
  const state = r.complete ? '자동 완성' : (r.custom_open ? '금액 필요 ' + r.custom_open + '줄' : '확인 필요');
  const badge = cell(tr, state, r.complete ? 'foms-ps__ok' : 'foms-ps__need');
  if (r.revision) badge.textContent += ' · 수정본';
  if (r.needs && r.needs.length) badge.title = r.needs.join('\n');
}

function openButton(root: HTMLElement, r: Pending): HTMLButtonElement {
  const open = button('foms-ps__btn', r.draft_id ? '초안 열기' : '명세서 만들기');
  open.addEventListener('click', async function () {
    open.disabled = true;
    const res = await call<{ id: number }>(root.getAttribute('data-api') + '/orders/' + r.order_id + '/draft', {});
    if (!res.ok) { open.disabled = false; status(root, res.error); return; }
    window.location.href = root.getAttribute('data-page') + '/' + res.data.id;
  });
  return open;
}

function drawRow(root: HTMLElement, t: HTMLTableElement, r: Pending): void {
  const tr = row(t, r);
  cell(tr, r.date || '-');
  cell(tr, r.org_name);
  cell(tr, r.customer_name);
  cell(tr, r.products + '개');
  cell(tr, won(r.total), 'foms-ps__num');
  stateCell(tr, r);
  tr.appendChild(el('td')).appendChild(openButton(root, r));
}

export function drawPending(root: HTMLElement, rows: Pending[]): void {
  const box = part(root, '[data-ps-pending]');
  box.textContent = '';
  if (!rows.length) { box.appendChild(el('p', 'text-muted small', '발행할 주문이 없습니다.')); return; }
  BUCKETS.forEach(function ([bucket, title]) {
    const list = rows.filter(function (r) { return r.bucket === bucket; });
    if (!list.length) return;
    box.appendChild(el('h3', 'foms-ps__bucket', title + ' · ' + list.length + '건'));
    const t = table(['출고일', '협력사', '고객', '제품', '합계', '상태', '']);
    list.forEach(function (r) { drawRow(root, t, r); });
    box.appendChild(t);
  });
}
