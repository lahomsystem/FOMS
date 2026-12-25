/** 유상 · 무상을 정해 저장한다. */
import { updateAsBillingBadge } from './billing';
import { highlightTimelineStatic } from './highlight';
import { orderIdOf } from './orders';
import { refreshRoundChart } from './round-chart';
import { updateAsCellSummary } from './timeline-cell';
import { readTimelineJson } from './timeline';

/**
 * 비용 판정 폼 전송 → 판정 표기·상태 배지·타임라인·셀 요약을 응답으로 갱신(재조회 없음).
 *
 * 전환 사유 필수 판정은 서버(400)가 소유한다 — 클라가 미리 막으면 규칙이 두 곳에 산다.
 */
export async function submitBillingDecision(form) {
  if (!form || form.dataset.busy === '1') return; // quick-add와 동일한 재진입 가드
  const timeline = form.closest('.as-timeline, .as-rchart');
  const orderId = orderIdOf(timeline);
  const typeEl = form.querySelector('.as-billing-type');
  const amountEl = form.querySelector('.as-billing-amount');
  const reasonEl = form.querySelector('.as-billing-reason');
  if (!orderId || !typeEl) return;
  const payload = { type: typeEl.value, reason: (reasonEl && reasonEl.value || '').trim() };
  const amountRaw = (amountEl && amountEl.value || '').trim();
  // 빈 금액을 실어 보내면 서버가 "명시적 삭제"로 읽어 확정 청구액을 지운다 —
  // 값이 있을 때만 키를 넣어 기존 금액 보존 경로를 탄다.
  if (payload.type === 'paid' && amountRaw !== '') payload.amount = Number(amountRaw);
  const submitBtn = form.querySelector('.as-timeline__submit');
  form.dataset.busy = '1';
  if (submitBtn) submitBtn.disabled = true;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/billing', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify(payload),
    });
    const data = await readTimelineJson(res);
    if (!data.success) throw new Error(data.message || '판정 저장 실패');
    const state = timeline.querySelector('.as-billing-state');
    if (state) {
      state.textContent = '비용 ' + (data.state_text || '');
      state.dataset.billingType = payload.type;
    }
    updateAsBillingBadge(orderId, data.badge_html);
    // 판정 이벤트가 실제로 기록됐을 때만(동일 유형 재확정은 html이 빈 문자열) 스트림·셀 갱신.
    if (data.html) {
      const stream = timeline.querySelector('.as-timeline__stream');
      if (stream) {
        stream.insertAdjacentHTML('afterbegin', data.html);
        highlightTimelineStatic(stream);
        const empty = timeline.querySelector('.as-timeline__empty');
        if (empty) empty.remove();
      }
      updateAsCellSummary(orderId, data.html, { line: 'recent', countDelta: 1 });
    }
    form.remove();
    // 차트: 비용 이벤트는 상태 카드 이력으로 흡수된다(스트림 없음) — 재조회로 반영.
    if (timeline.classList.contains('as-rchart')) await refreshRoundChart(orderId);
  } catch (err) {
    // 400(사유 누락·금액 오류)·403에서 입력을 잃지 않는다 — 폼을 연 채로 둔다.
    alert(String(err && err.message || err || '판정 저장 중 오류'));
  } finally {
    form.dataset.busy = '';
    if (submitBtn) submitBtn.disabled = false;
  }
}
