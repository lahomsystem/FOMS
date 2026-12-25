/** 완료일을 지운 주문이 어느 탭으로 갔는지 그 자리에 알린다. */
import { buildAsDashboardUrl } from './config';
import { orderIdOf } from './orders';

// ───────── 완료 탭 잔류 안내 줄(목업 1-A) ─────────
// 되돌리기가 성공하면 그 행은 완료 탭 조건(as_completed_date IS NOT NULL)에서 빠진다.
// 예전에는 곧바로 미완료 탭으로 리다이렉트했는데, 그러면 "누른 순간 화면이 통째로
// 바뀌고 행이 사라진" 것처럼 보여 CS 가 "주문이 없어졌다"고 읽었다. 목업 1-A 대로
// **그 자리에** 왜 사라지는지 남기고(안내 줄) 행만 1.5초 뒤 접는다.
const AS_MOVE_NOTICE_ROW_DELAY_MS = 1500;

/**
 * 완료 탭 PC 표에서 **화면에 보이는** 그 주문의 행을 찾는다.
 *
 * 보이지 않으면(모바일 폭에서 표가 통째로 d-none 등) 안내 줄을 낼 자리가 없다 —
 * 그럴 때는 호출부가 기존 리다이렉트로 돌아가야 사용자가 결과를 볼 수 있다.
 *
 * @param {string} orderId 주문 id.
 * @returns {HTMLTableRowElement|null}
 */
export function getVisibleAsTableRowForOrder(orderId) {
  if (!orderId) return null;
  const row = document.querySelector(`#as-dashboard-table tbody tr[data-order-id="${orderId}"]`);
  return row && row.offsetParent !== null ? row : null;
}

/** 그 주문에 이미 떠 있는 안내 줄을 걷어낸다(같은 행을 두 번 되돌린 경우). */
function removeAsMoveNotice(orderId) {
  document.querySelectorAll(`tr[data-as-moverow="${orderId}"]`).forEach((el) => el.remove());
}

/**
 * 안내 줄 한 줄(`<tr>`)을 만든다. 사용자 값(고객명)은 전부 textContent 로만 넣는다.
 *
 * @param {string} orderId 주문 id.
 * @param {string} customerName 고객명(빈 값 허용).
 * @param {number} colSpan 표 컬럼 수(행에서 실측 — 컬럼이 늘어도 안 깨진다).
 * @returns {HTMLTableRowElement}
 */
function buildAsMoveNoticeRow(orderId, customerName, colSpan) {
  const tr = document.createElement('tr');
  tr.className = 'erp-as-moverow';
  tr.dataset.asMoverow = String(orderId);
  // 상시 안내 줄이라 전역 .alert 자동 닫힘(5초)에 걸리면 안 된다(방어적 표식).
  tr.dataset.fomsNoAutodismiss = '1';
  const td = document.createElement('td');
  td.colSpan = colSpan;
  const box = document.createElement('div');
  box.className = 'erp-as-move';
  const ico = document.createElement('span');
  ico.className = 'erp-as-move__ico';
  ico.setAttribute('aria-hidden', 'true');
  ico.textContent = '↗';
  const txt = document.createElement('span');
  txt.className = 'erp-as-move__txt';
  const strong = document.createElement('b');
  strong.textContent = `#${orderId}${customerName ? ' ' + customerName : ''} — 미완료 탭으로 옮겼어요.`;
  txt.appendChild(strong);
  txt.appendChild(document.createTextNode(
    ' 완료를 되돌려서 «완료» 조건에서 빠졌어요. 없어진 게 아니에요.'));
  const go = document.createElement('a');
  go.className = 'erp-as-move__go';
  go.href = buildAsDashboardUrl({ tab: 'incomplete', status: 'AS_RECEIVED', focus_order: orderId });
  go.textContent = '미완료 탭에서 보러가기 ▸';
  const close = document.createElement('button');
  close.type = 'button';
  close.className = 'erp-as-move__x';
  close.dataset.asMoveClose = String(orderId);
  close.textContent = '닫기';
  box.append(ico, txt, go, close);
  td.appendChild(box);
  tr.appendChild(td);
  return tr;
}

/**
 * 되돌리기 성공 직후 그 행 자리에 안내 줄을 남기고, 1.5초 뒤 행만 접는다.
 *
 * @param {HTMLInputElement} input 완료일 인풋(고객명 출처).
 * @param {HTMLTableRowElement} row 안내 줄을 붙일 행.
 * @returns {void}
 */
export function showAsReopenMoveNotice(input, row) {
  const orderId = orderIdOf(input);
  removeAsMoveNotice(orderId);
  const notice = buildAsMoveNoticeRow(
    orderId, (input.dataset.asCustomerName || '').trim(), row.cells.length || 1);
  row.parentNode.insertBefore(notice, row.nextSibling);
  row.classList.add('erp-as-row--leaving');
  window.setTimeout(() => {
    row.classList.add('erp-as-row--gone');
  }, AS_MOVE_NOTICE_ROW_DELAY_MS);
  notice.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

// 안내 줄 '닫기' — 문서 위임이라 fragment 스왑·행 재렌더 뒤에도 산다.
const onMoveNoticeClose = (e) => {
  const btn = e.target && e.target.closest ? e.target.closest('[data-as-move-close]') : null;
  if (!btn) return;
  removeAsMoveNotice(btn.dataset.asMoveClose);
};
