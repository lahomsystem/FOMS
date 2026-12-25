/** 입금 장부의 협력사 고르기, 잔액, 덜 받은 명세서, 최근 입금 표를 그린다. */
import { button, el, part } from '../lib/dom';

export type Payment = {
  id: number; paid_on: string; amount: number; doc_no: string | null; memo: string; voided: boolean; void_reason: string;
};

export type Ledger = {
  org_id: number | null; balance: number; orgs: { id: number; name: string }[];
  statements: { id: number; date: string; doc_no: string; left: number }[]; payments: Payment[];
};

type Remove = (payment: Payment) => void;

function won(n: number): string { return Number(n || 0).toLocaleString('ko-KR') + '원'; }

export function today(): string {
  const d = new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
}

function drawPayment(body: HTMLElement, p: Payment, remove: Remove): void {
  const tr = body.appendChild(el('tr', p.voided ? 'foms-ps__void' : null));
  tr.appendChild(el('td', null, p.paid_on));
  tr.appendChild(el('td', 'foms-ps__num', won(p.amount)));
  tr.appendChild(el('td', null, p.doc_no || '-'));
  tr.appendChild(el('td', null, p.memo + (p.voided ? ' · 지움: ' + p.void_reason : '')));
  const cell = tr.appendChild(el('td'));
  if (p.voided) return;
  const del = cell.appendChild(button('foms-ps__btn foms-ps__btn--danger', '지우기'));
  del.addEventListener('click', function () { remove(p); });
}

function drawList(root: HTMLElement, data: Ledger, remove: Remove): void {
  const list = part(root, '[data-pay-list]');
  list.textContent = '';
  if (!data.payments.length) { list.appendChild(el('p', 'text-muted small', '아직 기록한 입금이 없습니다.')); return; }
  const t = list.appendChild(el('table', 'foms-ps__table'));
  const head = t.appendChild(el('thead')).appendChild(el('tr'));
  ['입금일', '금액', '명세서', '메모', ''].forEach(function (h) { head.appendChild(el('th', null, h)); });
  const body = t.appendChild(el('tbody'));
  data.payments.forEach(function (p) { drawPayment(body, p, remove); });
}

function addOption(select: HTMLElement, text: string, value: number | ''): HTMLOptionElement {
  const opt = select.appendChild(el('option', null, text));
  opt.value = String(value);
  return opt;
}

export function drawLedger(root: HTMLElement, data: Ledger, remove: Remove): void {
  const orgs = part(root, '[data-pay-org]');
  orgs.textContent = '';
  data.orgs.forEach(function (o) { addOption(orgs, o.name, o.id).selected = o.id === data.org_id; });
  part(root, '[data-pay-balance]').textContent = data.org_id ? '지금 잔액 ' + won(data.balance) : '';
  part<HTMLAnchorElement>(root, '[data-pay-export]').href =
    root.getAttribute('data-api') + '/export.csv?org_id=' + (data.org_id || '') + '&month=' + today().slice(0, 7);
  const statements = part(root, '[data-pay-statements]');
  statements.textContent = '';
  addOption(statements, '고르지 않음 (오래된 명세서부터 채움)', '');
  data.statements.forEach(function (s) { addOption(statements, s.date + ' · ' + s.doc_no + ' · 남은 ' + won(s.left), s.id); });
  drawList(root, data, remove);
}
