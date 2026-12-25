/** 유상 · 무상 표시를 누르면 그것만 거르고, 정하는 칸을 연다. */
import { buildAsDashboardUrl } from './config';
import { findOneInOrderScopes } from './orders';

// 상태 셀 비용 배지 클릭 → 그 비용 상태로 목록 필터. "비용 필터가 있는 줄 몰랐다"는
// 실사용 피드백의 발견성 보강이다(필터 select 자체는 이미 동작 — 스테이징 실측 확인).
// 문서 위임인 이유: 같은 배지를 판정 변경 API 응답(updateAsBillingBadge)도 꽂아 넣는데,
// 그 마크업엔 현재 탭·검색어 컨텍스트가 없다. 여기서 현재 URL로 조립하면 두 경로가 같아진다.
function applyBillingFilterFromBadge(badge) {
  const kind = badge.dataset.billingFilter;
  if (!kind) return;
  // 같은 값 재클릭 = 해제(토글). buildAsDashboardUrl은 빈 값이면 파라미터를 지운다.
  const current = new URLSearchParams(window.location.search).get('billing') || '';
  window.location.href = buildAsDashboardUrl({ billing: current === kind ? '' : kind });
}

function onBillingBadgeClick(e) {
  const badge = e.target.closest && e.target.closest('.erp-as-billing-badge[data-billing-filter]');
  if (badge) applyBillingFilterFromBadge(badge);
}

// role="button"은 Enter/Space 동작을 공짜로 주지 않는다(네이티브 button이 아니므로).
function onBillingBadgeKey(e) {
  if (e.key !== 'Enter' && e.key !== ' ') return;
  const badge = e.target.closest && e.target.closest('.erp-as-billing-badge[data-billing-filter]');
  if (!badge) return;
  e.preventDefault();
  applyBillingFilterFromBadge(badge);
}

/** 상태 셀의 비용 배지를 서버 렌더 html로 교체(무배지면 제거). PC 표면 전용. */
export function updateAsBillingBadge(orderId, html) {
  const cell = findOneInOrderScopes(orderId, '.erp-as-status-cell');
  if (!cell) return; // 모바일 카드에는 상태 셀이 없다
  const old = cell.querySelector('.erp-as-billing-badge');
  if (old) old.remove();
  if (html) cell.insertAdjacentHTML('beforeend', html);
}

// 판정 변경 버튼 → 헤더 아래 인라인 폼(멱등). 접수 모달이 안내하는 "AS 대시보드에서 변경".
function onBillingEdit(e) {
  const btn = e.target.closest && e.target.closest('.as-billing-edit');
  if (!btn) return;
  const timeline = btn.closest('.as-timeline, .as-rchart');
  const header = btn.closest('.as-timeline__header, .as-rchart-head');
  if (!timeline || !header || timeline.querySelector('.as-billing-form')) return;
  const state = timeline.querySelector('.as-billing-state');
  const current = (state && state.dataset.billingType) || 'free';
  const form = document.createElement('form');
  form.className = 'as-billing-form';
  form.setAttribute('data-foms-erp-no-shell', ''); // 셸 GET submit 가로채기 회피
  form.innerHTML = '<select class="as-billing-type erp-pro-select" aria-label="비용 판정">'
    + '<option value="free">무상</option><option value="paid">유상</option>'
    + '<option value="undecided">미정</option></select>'
    + '<input type="number" min="0" step="1000" class="as-billing-amount erp-pro-input" placeholder="금액(원)" aria-label="유상 금액">'
    + '<input type="text" class="as-billing-reason erp-pro-input" placeholder="사유 (확정 후 전환 시 필수)" aria-label="판정 사유">'
    + '<button type="submit" class="btn btn-sm btn-primary as-timeline__submit">저장</button>'
    + '<button type="button" class="btn btn-sm btn-link as-billing-cancel">취소</button>';
  const typeEl = form.querySelector('.as-billing-type');
  const amountEl = form.querySelector('.as-billing-amount');
  typeEl.value = current;
  amountEl.hidden = current !== 'paid';
  typeEl.addEventListener('change', function () { amountEl.hidden = typeEl.value !== 'paid'; });
  header.after(form);
  typeEl.focus();
}

function onBillingCancel(e) {
  const cancel = e.target.closest && e.target.closest('.as-billing-cancel');
  if (cancel) cancel.closest('.as-billing-form').remove();
}
