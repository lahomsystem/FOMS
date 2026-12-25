/** 어느 단계로 옮길 수 있는지 가린다. */
import { LABELS, RANK, adminTargetKind, drawingWarningText } from './words';

function syncDrawingWarning(to) {
  const modalEl = document.getElementById('erpStageOverrideModal');
  const box = document.getElementById('erp-stage-override-drawing-warning');
  if (!modalEl || !box) return;
  const known = modalEl.getAttribute('data-drawing-known') === '1';
  const msg = drawingWarningText(known ? modalEl.getAttribute('data-drawing-status') : null, to);
  box.textContent = msg;
  box.classList.toggle('d-none', !msg);
}

export function forceMoveNotice(from, to) {
  const fromLabel = LABELS[from] || from || '현재 단계';
  const toLabel = LABELS[to] || to || '목표 단계';
  return (
    '「' + fromLabel + '」에서 「' + toLabel + '」(으)로는 바로 이동할 수 없습니다.\n' +
    '단계 강제 변경이 필요합니다.'
  );
}

export function confirmForceMove(from, to) {
  return window.confirm(forceMoveNotice(from, to) + '\n계속할까요?');
}

export function confirmForceMoveBulk(count, to) {
  const toLabel = LABELS[to] || to || '목표 단계';
  return window.confirm(
    '선택한 ' + count + '건은 「' + toLabel + '」(으)로 바로 이동할 수 없습니다.\n' +
    '단계 강제 변경이 필요합니다.\n계속할까요?'
  );
}

export function formatFromStages(fromStages) {
  const seen = {};
  const labels = [];
  (fromStages || []).forEach(function (code) {
    const c = String(code || '').trim();
    if (!c || seen[c]) return;
    seen[c] = 1;
    labels.push((LABELS[c] || c) + ' (' + c + ')');
  });
  if (!labels.length) return '—';
  if (labels.length === 1) return labels[0];
  return '여러 단계: ' + labels.join(', ');
}

function rankOf(code) {
  const c = String(code || '').trim();
  return Object.prototype.hasOwnProperty.call(RANK, c) ? RANK[c] : -1;
}

export function classifyMove(from, to) {
  const fr = rankOf(from);
  const tr = rankOf(to);
  if (!from || !to || String(from) === String(to)) return 'same';
  if (fr < 0 || tr < 0) return 'jump';
  if (tr < fr) return 'regress';
  if (tr === fr + 1) return 'advance';
  if (tr > fr + 1) return 'skip';
  return 'same';
}

const LOGISTICS_CODES = {
  MEASURED: 1,
  REGIONAL_MEASURED: 1,
  SCHEDULED: 1,
  SHIPPED_PENDING: 1,
  COMPLETED: 1,
  AS_RECEIVED: 1,
  AS_COMPLETED: 1,
  AS: 1,
  ON_HOLD: 1,
  DELETED: 1
};

function isLogisticsCode(code) {
  return !!LOGISTICS_CODES[String(code || '').trim()];
}

export function needsOverride(from, to) {
  // 물류↔물류만 보드 confirm 경로. 메인→COMPLETED 등 ERP 폼 스킵은 계속 override.
  if (isLogisticsCode(from) && isLogisticsCode(to)) return false;
  const mode = classifyMove(from, to);
  return mode === 'regress' || mode === 'skip' || mode === 'jump';
}

function modeHint(mode) {
  if (mode === 'regress') return '역행 — 사유·확인 필수';
  if (mode === 'skip') return '단계 건너뛰기 — 사유·확인 필수';
  if (mode === 'advance') return '인접 전진 (일반 경로도 가능)';
  if (mode === 'jump') return '특수 이동 — 사유·확인 필수';
  return '';
}

export function resolveOrderId(explicit) {
  if (explicit) return Number(explicit);
  const cfg = document.getElementById('erp-order-config');
  if (cfg && cfg.dataset.orderId) return Number(cfg.dataset.orderId);
  const card = document.querySelector('[data-erp-order-id]');
  if (card && card.getAttribute('data-erp-order-id')) {
    return Number(card.getAttribute('data-erp-order-id'));
  }
  return 0;
}

export function canOverride() {
  const modal = document.getElementById('erpStageOverrideModal');
  if (modal && modal.getAttribute('data-can-stage-override') === '1') return true;
  const role = String(window.MY_ROLE || '').toUpperCase();
  return role === 'ADMIN' || role === 'MANAGER';
}

export function currentStageFromUi() {
  const el = document.getElementById('erp-workflow-stage');
  if (el && el.value) return String(el.value).trim();
  return '';
}

// STATE-FORM-01 stale tab 방어: override 는 서버 mutation_version 을 If-Match 로 실어
// 오래된 탭이 상태를 덮어쓰지 못하게 한다. 폼 GET/저장이 노출한 최신 버전을 재사용하고,
// 알 수 없으면 헤더를 생략한다(서버는 precondition 없이 진행 — 하위호환).
export function currentMutationVersion() {
  const v = window.__erpLastMutationVersion;
  return typeof v === 'number' && isFinite(v) ? v : null;
}

export function showError(msg) {
  const box = document.getElementById('erp-stage-override-error');
  if (!box) return;
  box.textContent = msg || '';
  box.classList.toggle('d-none', !msg);
}

// 열린 AS(접수 · 처리 중)가 이번 변경에 걸리는가 — 일괄은 'AS 주문도 함께' 체크, 주문 화면은 AS 배지(data-erp-as-status).
function openAsInScope() {
  const includeAsRow = document.getElementById('erp-stage-override-include-as-row');
  if (includeAsRow && !includeAsRow.classList.contains('d-none')) {
    const includeAsEl = document.getElementById('erp-stage-override-include-as');
    return !!(includeAsEl && includeAsEl.checked);
  }
  return !!document.querySelector('[data-erp-as-status="AS_RECEIVED"], [data-erp-as-status="AS"]');
}

export function syncModeHint() {
  const fromEl = document.getElementById('erp-stage-override-from');
  const toEl = document.getElementById('erp-stage-override-to');
  const hint = document.getElementById('erp-stage-override-mode-hint');
  if (!fromEl || !toEl || !hint) return;
  const from = fromEl.getAttribute('data-stage-code') || '';
  const to = toEl.value;
  const mode = classifyMove(from, to);
  const kind = adminTargetKind(to);
  hint.textContent = kind ? '' : modeHint(mode);
  syncDrawingWarning(kind ? '' : to);
  // AS·삭제를 고르면 무슨 일이 일어나는지 한 줄로 띄운다.
  const warn = document.getElementById('erp-stage-override-target-warning');
  if (warn) {
    let msg = '';
    if (kind === 'AS') msg = warn.getAttribute('data-warning-as') || '';
    else if (kind === 'DELETED') msg = warn.getAttribute('data-warning-deleted') || '';
    // 본공정 목표인데 열린 AS 가 걸려 있으면 단계만 옮기고 AS 표시는 남는다고 미리 알린다.
    else if (openAsInScope()) msg = warn.getAttribute('data-warning-as-kept') || '';
    warn.textContent = msg;
    warn.classList.toggle('d-none', !msg);
  }
}
