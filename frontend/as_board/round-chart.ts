/** 회차 차트를 다시 받고, 해결 · 미해결 · 불량 표시를 저장한다. */
import { highlightTimelineStatic } from './highlight';
import { findOneInOrderScopes, orderIdOf } from './orders';
import { replaceAsCellSummary, updateAsCellSummary } from './timeline-cell';
import { readTimelineJson } from './timeline';

/**
 * ver7 회차 차트(T15c): 저장된 마지막 유형을 세그먼트 + 숨김 select 에 적용.
 * ver7 확정 사양 "마지막 선택 기억" — fragment 재조회로 차트가 통째 교체될 때마다
 * 다시 발라야 하므로 함수로 뺀다(초기 삽입·refresh 공용).
 */
export function applyChartTypeMemory(chart) {
  if (!chart) return;
  let saved = '';
  try { saved = window.localStorage.getItem('fomsAsRchartType') || ''; } catch (err) { /* 프라이버시 모드 */ }
  const btn = saved && chart.querySelector('.as-rchart-seg__btn[data-type="' + saved + '"]');
  if (!btn) return;
  chart.querySelectorAll('.as-rchart-seg__btn').forEach((b) => b.classList.toggle('is-on', b === btn));
  const typeEl = chart.querySelector('.as-timeline__type');
  if (typeEl) typeEl.value = saved;
}

/**
 * 차트 표면 쓰기 성공 후 fragment 재조회로 통째 갱신.
 *
 * 구 타임라인은 항목 1건 낙관 삽입으로 충분했지만, 차트는 쓰기 한 번에 슬롯 칩·
 * 회차 요약·상태 카드 이력·판정 버튼 노출이 함께 변한다 — 부분 갱신을 미러링하면
 * 서버 파생 로직(as_round_chart)이 클라에 두 벌 생긴다. 저장은 이미 성공했으므로
 * 재조회 실패는 조용히 삼킨다(다음 열기에서 회복).
 */
export async function refreshRoundChart(orderId) {
  const chart = findOneInOrderScopes(orderId, '.as-rchart');
  if (!chart) return;
  try {
    const res = await fetch('/erp/as/timeline/' + encodeURIComponent(orderId), {
      headers: { Accept: 'text/html' }, credentials: 'same-origin' });
    if (!res.ok) return;
    const holder = document.createElement('div');
    holder.innerHTML = await res.text();
    const fresh = holder.querySelector('.as-rchart');
    if (!fresh) return;
    chart.replaceWith(fresh);
    applyChartTypeMemory(fresh);
    highlightTimelineStatic(fresh);
  } catch (err) { /* 네트워크 오류 — 저장 자체는 완료 */ }
}

// 세그먼트 유형 토글(ver7 [C]) — 숨김 select 가 값 SSOT, localStorage 가 기억 SSOT.
function onChartTypeClick(e) {
  const seg = e.target.closest && e.target.closest('.as-rchart-seg__btn');
  if (!seg) return;
  e.preventDefault();
  const chart = seg.closest('.as-rchart');
  if (!chart) return;
  chart.querySelectorAll('.as-rchart-seg__btn').forEach((b) => b.classList.toggle('is-on', b === seg));
  const typeEl = chart.querySelector('.as-timeline__type');
  if (typeEl) typeEl.value = seg.dataset.type || 'memo';
  try { window.localStorage.setItem('fomsAsRchartType', seg.dataset.type || 'memo'); } catch (err) { /* no-op */ }
  const textEl = chart.querySelector('.as-timeline__text');
  if (textEl) textEl.focus();
}

// 회차 판정(완결/미결) — 전용 API. prompt 취소(null)=판정 중단(오클릭이 영구 기록이 되지 않게).
async function onVerdictClick(e) {
  const btn = e.target.closest && e.target.closest('.as-rchart-verdict-btn');
  if (!btn || btn.dataset.busy === '1') return;
  const orderId = orderIdOf(btn);
  const verdict = btn.dataset.verdict;
  if (!orderId || !verdict) return;
  const label = verdict === 'resolved' ? '완결' : '미결(다음 회차 시작)';
  const reason = window.prompt('회차 판정: ' + label + '\n판정 사유를 입력하세요(비워도 됩니다). 취소를 누르면 판정하지 않습니다.', '');
  if (reason === null) return;
  btn.dataset.busy = '1';
  btn.disabled = true;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/verdict', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify({ verdict: verdict, text: reason.trim() }),
    });
    const data = await readTimelineJson(res);
    if (!data.success) throw new Error(data.message || '판정 저장 실패');
    updateAsCellSummary(orderId, data.html, { line: 'recent', countDelta: 1 });
    await refreshRoundChart(orderId); // 회차 구조가 통으로 변한다(미결=새 회차 개시)
  } catch (err) {
    window.alert(String(err && err.message || err || '판정 저장 중 오류'));
  } finally {
    btn.dataset.busy = '';
    btn.disabled = false; // 재조회로 교체됐다면 detached 노드 — 무해한 no-op
  }
}

// 시공 잘못 켜기/끄기 → /as/fault. 저장되면 차트를 다시 불러와 머리 배지와 단추 글을 맞춘다.
async function onFaultToggle(e) {
  const btn = e.target.closest && e.target.closest('.as-fault-toggle');
  if (!btn || btn.dataset.busy === '1') return;
  const orderId = btn.dataset.orderId;
  const cycleId = btn.dataset.cycleId;
  if (!orderId || !cycleId) return;
  btn.dataset.busy = '1';
  btn.disabled = true;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/fault', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify({ cycle_id: cycleId, value: btn.dataset.faultOn !== '1' }),
    });
    const data = await readTimelineJson(res);
    if (!data.success) throw new Error(data.error || data.message || '시공 잘못 표시를 저장하지 못했습니다');
    // 옆 'AS 내용' 요약 칸도 방금 남은 기록 한 줄로 바꾼다(새로 고침 없이).
    replaceAsCellSummary(orderId, data.data && data.data.cell_html);
    await refreshRoundChart(orderId);
  } catch (err) {
    alert(String(err && err.message || err || '시공 잘못 표시를 저장하지 못했습니다'));
  } finally {
    btn.dataset.busy = '';
    btn.disabled = false;
  }
}
