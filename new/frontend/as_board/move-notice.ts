/** 완료일을 지운 주문이 어느 탭으로 갔는지 그 자리에 알린다. */
import { buildAsDashboardUrl } from './config';
import { closestOf } from './listen';
import { orderIdOf } from './orders';

const AS_MOVE_NOTICE_ROW_DELAY_MS = 1500;

/**
 * 화면에 보이는 그 주문의 줄. 휴대폰 너비에서는 표가 숨어 있어 null 이고,
 * 그때는 부르는 쪽이 미완료 탭으로 넘어가 결과를 보여 준다.
 */
export function getVisibleAsTableRowForOrder(orderId: string): HTMLTableRowElement | null {
  if (!orderId) return null;
  const row = document.querySelector<HTMLTableRowElement>(`#as-dashboard-table tbody tr[data-order-id="${orderId}"]`);
  return row && row.offsetParent !== null ? row : null;
}

/** 그 주문에 이미 떠 있는 알림 줄을 지운다. */
function removeAsMoveNotice(orderId: string): void {
  document.querySelectorAll(`tr[data-as-moverow="${orderId}"]`).forEach((el) => el.remove());
}

const NOTICE =
  '<div class="erp-as-move"><span class="erp-as-move__ico" aria-hidden="true">↗</span>' +
  '<span class="erp-as-move__txt"><b></b> 완료를 되돌려서 «완료» 조건에서 빠졌어요. 없어진 게 아니에요.</span>' +
  '<a class="erp-as-move__go">미완료 탭에서 보러가기 ▸</a>' +
  '<button type="button" class="erp-as-move__x">닫기</button></div>';

/** 알림 줄 하나를 만든다. 손님 이름은 글로만 넣는다. */
function buildAsMoveNoticeRow(orderId: string, customerName: string, colSpan: number): HTMLTableRowElement {
  const tr = document.createElement('tr');
  tr.className = 'erp-as-moverow';
  tr.dataset.asMoverow = orderId;
  tr.dataset.fomsNoAutodismiss = '1';
  const td = document.createElement('td');
  td.colSpan = colSpan;
  td.innerHTML = NOTICE;
  const strong = td.querySelector('b');
  if (strong) strong.textContent = `#${orderId}${customerName ? ' ' + customerName : ''} — 미완료 탭으로 옮겼어요.`;
  td.querySelector('a')?.setAttribute(
    'href',
    buildAsDashboardUrl({ tab: 'incomplete', status: 'AS_RECEIVED', focus_order: orderId }),
  );
  td.querySelector('button')?.setAttribute('data-as-move-close', orderId);
  tr.appendChild(td);
  return tr;
}

/** 되돌린 줄 아래에 알림 줄을 남기고, 되돌린 줄은 1.5초 뒤에 접는다. */
export function showAsReopenMoveNotice(input: HTMLInputElement, row: HTMLTableRowElement): void {
  const orderId = orderIdOf(input);
  removeAsMoveNotice(orderId);
  const notice = buildAsMoveNoticeRow(orderId, (input.dataset.asCustomerName || '').trim(), row.cells.length || 1);
  row.after(notice);
  row.classList.add('erp-as-row--leaving');
  window.setTimeout(() => {
    row.classList.add('erp-as-row--gone');
  }, AS_MOVE_NOTICE_ROW_DELAY_MS);
  notice.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

export function onMoveNoticeClose(e: MouseEvent): void {
  const btn = closestOf(e, '[data-as-move-close]');
  if (btn) removeAsMoveNotice(btn.dataset.asMoveClose || '');
}
