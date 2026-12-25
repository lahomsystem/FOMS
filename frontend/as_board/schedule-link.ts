/** 가까운 일정에 이은 것을 바꾸거나 푼다. */
import { buildAsDashboardUrl } from './config';
import { getDateFieldSaveState, saveDateField } from './date-fields';
import { getDateInputsForOrder } from './orders';
import { showFeedback } from './state';

/**
 * 응답 본문을 텍스트로 받아 방어적으로 JSON 파싱한다(선례: shipment-dashboard.js).
 *
 * 세션 만료 리다이렉트는 HTML을 200/302로 돌려준다 — res.json()을 바로 쓰면
 * SyntaxError가 나고, .catch가 없으면 버튼이 아무 반응 없이 죽는다(무음 실패).
 * 파싱 실패는 상태코드를 담은 실패 객체로 접어 호출부가 항상 메시지를 낼 수 있게 한다.
 */
export function parseJsonResponse(r) {
  return r.text().then(function (text) {
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch (e) {
      data = null;
    }
    if (!data || typeof data !== 'object') {
      data = { success: false, message: '서버 응답 오류 (' + r.status + ')' };
    }
    return { ok: r.ok, status: r.status, data: data };
  });
}

/** POST /api/orders/<id>/as/schedule-link — body는 {action, ref_order_id?, ref_date?}. */
export function postScheduleLink(asOrderId, body) {
  return fetch('/api/orders/' + encodeURIComponent(asOrderId) + '/as/schedule-link', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    credentials: 'same-origin',
    body: JSON.stringify(body),
  }).then(parseJsonResponse);
}

/** 링크 API 응답에서 사람이 읽을 실패 사유를 뽑는다(없으면 기본 문구). */
export function scheduleLinkErrorText(res, fallback) {
  const d = (res && res.data) || {};
  return String(d.message || d.error || fallback);
}

/**
 * 재적용 1단계 — 기존 날짜 저장 경로(saveDateField)를 그대로 태운다.
 *
 * 새 날짜 쓰기 엔드포인트/포맷을 만들지 않는 이유: as_visit_date 쓰기는
 * POST /api/update_order_field 하나가 SSOT고, 그 경로가 as_log에 '방문일 확정'
 * system 항목까지 남긴다. 여기서 직접 fetch하면 그 부수효과와 화면 동기화가 갈라진다.
 * saveDateField는 실패 시 입력값을 원래대로 되돌리고 throw한다(silent=토스트만 억제).
 */
async function applyRefDateToAsVisit(orderId, refCurrentDate) {
  const input = getDateInputsForOrder(orderId, 'as_visit_date')[0];
  if (!input) throw new Error('방문일 입력을 찾을 수 없습니다. 새로고침 후 다시 시도해주세요.');
  // 순서 주의: 저장 상태는 첫 조회 시점의 input.value 로 savedValue 를 굳힌다.
  // 값을 먼저 바꾸면 savedValue == value 가 되어 saveDateField 가 skipped 로 빠지고
  // 요청이 아예 안 나간다(무음 no-op). 그래서 상태를 먼저 깨운다.
  getDateFieldSaveState(input);
  input.value = refCurrentDate;
  return saveDateField(input, { silent: true });
}

// 행 액션 3종(재적용/무시/연결 해제). 성공 후 목록 재조회는 이 파일의 기존 방식
// (buildAsDashboardUrl + focus_order)을 그대로 쓴다 — 배지 문구·배너 카운트의 SSOT가
// 서버(as_dashboard_display)라 클라에서 라벨을 다시 조립하면 두 구현으로 갈라진다.
async function onDriftClick(e) {
  const btn = e.target.closest('.js-as-drift-relink, .js-as-drift-ack, .js-as-drift-unlink');
  if (!btn) return;
  e.stopPropagation();
  e.preventDefault();
  const orderId = btn.dataset.asOrderId;
  if (!orderId) return;
  const refCurrentDate = btn.dataset.refCurrentDate || '';
  const isRelink = btn.classList.contains('js-as-drift-relink');
  const isUnlink = btn.classList.contains('js-as-drift-unlink');
  if (isUnlink && !window.confirm('기준 일정 연결을 해제할까요? 출고 일정에 넣어 바뀐 방문일과 담당은 매칭 전으로 되돌립니다(그 뒤 직접 바꾼 값은 그대로 둡니다).')) return;
  // both_moved = 방문일도 손으로 따로 바뀐 상태 — 재적용은 그 값을 덮어쓴다(스펙 §4).
  if (isRelink && btn.dataset.driftState === 'both_moved'
    && !window.confirm('AS 방문일이 따로 변경돼 있습니다. 기준 주문의 새 일정(' + refCurrentDate + ')으로 덮어쓸까요?')) return;
  const action = isRelink ? 'relink' : (isUnlink ? 'unlink' : 'ack');
  btn.disabled = true;
  try {
    if (isRelink) {
      if (!refCurrentDate) throw new Error('기준 주문의 새 일정을 알 수 없습니다.');
      await applyRefDateToAsVisit(orderId, refCurrentDate);
    }
    const res = await postScheduleLink(orderId, { action: action });
    if (!res.ok || res.data.success !== true) {
      throw new Error(scheduleLinkErrorText(res, '기준 일정 처리에 실패했습니다.'));
    }
    // 연결만 풀고 방문일은 둔 경우(직접 바꾼 값이 있을 때) 서버가 안내 문구를 준다 — 이동 전에 보여 준다.
    if (isUnlink && res.data.message) window.alert(res.data.message);
    window.location.href = buildAsDashboardUrl({ focus_order: orderId });
  } catch (err) {
    btn.disabled = false;
    showFeedback(String((err && err.message) || err || '기준 일정 처리 중 오류가 발생했습니다.'), true);
  }
}
