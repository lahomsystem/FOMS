/** 표와 줄을 만든다. 줄마다 찾는 글과 주문 번호를 달아 둔다. */
import { el, part } from '../lib/dom';

/** 세 표의 줄이 함께 갖는 값. */
export type Order = { order_id: number; org_name: string; customer_name: string; doc_no?: string; date: string };

export function won(n: number | null | undefined): string { return n == null ? '' : Number(n).toLocaleString('ko-KR') + '원'; }

export function table(heads: string[]): HTMLTableElement {
  const t = el('table', 'foms-ps__table');
  const tr = t.appendChild(el('thead')).appendChild(el('tr'));
  heads.forEach(function (h) { tr.appendChild(el('th', null, h)); });
  t.appendChild(el('tbody'));
  return t;
}

export function cell(tr: HTMLElement, text: string, className?: string): HTMLTableCellElement {
  return tr.appendChild(el('td', className, text));
}

/** 띄어쓰기와 큰 글자, 작은 글자를 가리지 않고 찾게 한다. */
export function norm(text: string | null): string { return String(text || '').toLowerCase().replace(/\s+/g, ''); }

export function row(t: HTMLTableElement, r: Order, className?: string | null): HTMLTableRowElement {
  const tr = part(t, 'tbody').appendChild(el('tr', className || null));
  tr.setAttribute('data-ps-q', norm([r.customer_name, r.org_name, r.order_id, '#' + r.order_id, r.doc_no].join(' ')));
  tr.setAttribute('data-ps-order', String(r.order_id));
  return tr;
}

/** 줄 끝에 다른 화면으로 가는 단추를 단다. */
export function linkCell(tr: HTMLElement, text: string, href: string): void {
  const a = el('a', 'foms-ps__btn', text);
  a.href = href;
  tr.appendChild(el('td')).appendChild(a);
}
