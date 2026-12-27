/** 유상 · 무상 표시를 누르면 그것만 거르고, 정하는 칸을 연다. */
import { buildAsDashboardUrl } from './config';
import { closestOf } from './listen';
import { findOneInOrderScopes } from './orders';

const BADGE = '.erp-as-billing-badge[data-billing-filter]';

/** 같은 배지를 또 누르면 거르기를 푼다. */
function applyBillingFilterFromBadge(badge: HTMLElement): void {
  const kind = badge.dataset.billingFilter;
  if (!kind) return;
  const current = new URLSearchParams(window.location.search).get('billing') || '';
  window.location.href = buildAsDashboardUrl({ billing: current === kind ? '' : kind });
}

export function onBillingBadgeClick(e: MouseEvent): void {
  const badge = closestOf(e, BADGE);
  if (badge) applyBillingFilterFromBadge(badge);
}

/** 배지는 button 이 아니라서 키보드로 누르는 일을 따로 해 준다. */
export function onBillingBadgeKey(e: KeyboardEvent): void {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  const badge = closestOf(e, BADGE);
  if (!badge) return;
  e.preventDefault();
  applyBillingFilterFromBadge(badge);
}

/** 표의 비용 배지를 서버가 그려 준 것으로 바꾼다. 빈 글이면 지운다. 휴대폰 카드에는 이 칸이 없다. */
export function updateAsBillingBadge(orderId: string, html: string | undefined): void {
  const cell = findOneInOrderScopes(orderId, '.erp-as-status-cell');
  if (!cell) return;
  cell.querySelector('.erp-as-billing-badge')?.remove();
  if (html) cell.insertAdjacentHTML('beforeend', html);
}

const FORM_HTML =
  '<select class="as-billing-type erp-pro-select" aria-label="비용 판정">' +
  '<option value="free">무상</option><option value="paid">유상</option>' +
  '<option value="undecided">미정</option></select>' +
  '<input type="number" min="0" step="1000" class="as-billing-amount erp-pro-input" placeholder="금액(원)" aria-label="유상 금액">' +
  '<input type="text" class="as-billing-reason erp-pro-input" placeholder="사유 (확정 후 전환 시 필수)" aria-label="판정 사유">' +
  '<button type="submit" class="btn btn-sm btn-primary as-timeline__submit">저장</button>' +
  '<button type="button" class="btn btn-sm btn-link as-billing-cancel">취소</button>';

/** 비용 정하는 칸을 머리 아래에 연다. 이미 열려 있으면 그대로 둔다. */
export function onBillingEdit(e: MouseEvent): void {
  const btn = closestOf(e, '.as-billing-edit');
  const timeline = btn?.closest('.as-timeline, .as-rchart');
  const header = btn?.closest('.as-timeline__header, .as-rchart-head');
  if (!timeline || !header || timeline.querySelector('.as-billing-form')) return;
  const current = timeline.querySelector<HTMLElement>('.as-billing-state')?.dataset.billingType || 'free';
  const form = document.createElement('form');
  form.className = 'as-billing-form';
  form.setAttribute('data-foms-erp-no-shell', '');
  form.innerHTML = FORM_HTML;
  const typeEl = form.querySelector<HTMLSelectElement>('.as-billing-type');
  const amountEl = form.querySelector<HTMLInputElement>('.as-billing-amount');
  if (!typeEl || !amountEl) return;
  typeEl.value = current;
  amountEl.hidden = current !== 'paid';
  typeEl.addEventListener('change', () => {
    amountEl.hidden = typeEl.value !== 'paid';
  });
  header.after(form);
  typeEl.focus();
}

export function onBillingCancel(e: MouseEvent): void {
  closestOf(e, '.as-billing-cancel')?.closest('.as-billing-form')?.remove();
}
