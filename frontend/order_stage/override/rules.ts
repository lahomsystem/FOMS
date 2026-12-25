/** 어느 단계로 옮길 수 있는지 가린다. */
import { LABELS, RANK, adminTargetKind, drawingWarningText } from './words';
import type { OrderPage } from './types';

function syncDrawingWarning(to: string): void {
  const modalEl = document.getElementById('erpStageOverrideModal');
  const box = document.getElementById('erp-stage-override-drawing-warning');
  if (!modalEl || !box) return;
  const known = modalEl.getAttribute('data-drawing-known') === '1';
  const msg = drawingWarningText(known ? modalEl.getAttribute('data-drawing-status') : null, to);
  box.textContent = msg;
  box.classList.toggle('d-none', !msg);
}

function labelOf(code: string | null | undefined, unknownLabel: string): string {
  return LABELS[code || ''] || code || unknownLabel;
}

export function forceMoveNotice(from: string | null | undefined, to: string | null | undefined): string {
  const fromLabel = labelOf(from, '현재 단계');
  const toLabel = labelOf(to, '목표 단계');
  return (
    '「' + fromLabel + '」에서 「' + toLabel + '」(으)로는 바로 이동할 수 없습니다.\n' +
    '단계 강제 변경이 필요합니다.'
  );
}

export function confirmForceMove(from: string | null | undefined, to: string | null | undefined): boolean {
  return window.confirm(forceMoveNotice(from, to) + '\n계속할까요?');
}

export function confirmForceMoveBulk(count: number, to: string | null | undefined): boolean {
  const toLabel = labelOf(to, '목표 단계');
  return window.confirm(
    '선택한 ' + count + '건은 「' + toLabel + '」(으)로 바로 이동할 수 없습니다.\n' +
    '단계 강제 변경이 필요합니다.\n계속할까요?'
  );
}

export function formatFromStages(fromStages: (string | null | undefined)[] | null | undefined): string {
  const seen: Record<string, number> = {};
  const labels: string[] = [];
  (fromStages || []).forEach(function (code) {
    const c = String(code || '').trim();
    if (!c || seen[c]) return;
    seen[c] = 1;
    labels.push((LABELS[c] || c) + ' (' + c + ')');
  });
  if (!labels.length) return '—';
  const names = labels.join(', ');
  return labels.length === 1 ? names : '여러 단계: ' + names;
}

type Move = 'same' | 'jump' | 'regress' | 'advance' | 'skip';

function rankOf(code: string | null | undefined): number {
  const c = String(code || '').trim();
  return Object.prototype.hasOwnProperty.call(RANK, c) ? RANK[c] ?? -1 : -1;
}

/** 옮기는 방향. 앞으로 한 칸(advance)만 까닭 없이 옮길 수 있다. */
export function classifyMove(from: string | null | undefined, to: string | null | undefined): Move {
  const fr = rankOf(from);
  const tr = rankOf(to);
  if (!from || !to || String(from) === String(to)) return 'same';
  if (fr < 0 || tr < 0) return 'jump';
  if (tr < fr) return 'regress';
  if (tr === fr + 1) return 'advance';
  if (tr > fr + 1) return 'skip';
  return 'same';
}

const LOGISTICS_CODES: Record<string, number> = {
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

function isLogisticsCode(code: string | null | undefined): boolean {
  return !!LOGISTICS_CODES[String(code || '').trim()];
}

export function needsOverride(from: string | null | undefined, to: string | null | undefined): boolean {
  // 물류끼리 옮길 때만 확인 창을 쓴다. 본 단계에서 완료로 건너뛰는 것 같은 일은 사유를 묻는다.
  if (isLogisticsCode(from) && isLogisticsCode(to)) return false;
  const mode = classifyMove(from, to);
  return mode === 'regress' || mode === 'skip' || mode === 'jump';
}

function modeHint(mode: Move): string {
  if (mode === 'regress') return '역행 — 사유·확인 필수';
  if (mode === 'skip') return '단계 건너뛰기 — 사유·확인 필수';
  if (mode === 'advance') return '인접 전진 (일반 경로도 가능)';
  if (mode === 'jump') return '특수 이동 — 사유·확인 필수';
  return '';
}

export function resolveOrderId(explicit?: number | string | null): number {
  if (explicit) return Number(explicit);
  const cfg = document.getElementById('erp-order-config');
  if (cfg && cfg.dataset.orderId) return Number(cfg.dataset.orderId);
  const card = document.querySelector('[data-erp-order-id]');
  if (card && card.getAttribute('data-erp-order-id')) {
    return Number(card.getAttribute('data-erp-order-id'));
  }
  return 0;
}

export function canOverride(): boolean {
  const modal = document.getElementById('erpStageOverrideModal');
  if (modal && modal.getAttribute('data-can-stage-override') === '1') return true;
  const role = String((window as OrderPage).MY_ROLE || '').toUpperCase();
  return role === 'ADMIN' || role === 'MANAGER';
}

export function currentStageFromUi(): string {
  const el = document.getElementById('erp-workflow-stage') as HTMLSelectElement | null;
  if (el && el.value) return String(el.value).trim();
  return '';
}

// 오래 열어 둔 탭이 남이 고친 상태를 덮어쓰지 못하게 판 번호를 If-Match 로 함께 보낸다.
// 화면이 주문을 읽거나 저장할 때 받은 번호를 쓴다. 번호를 모르면 머리글을 빼고, 그때 서버는
// 번호를 견주지 않고 진행한다.
export function currentMutationVersion(): number | null {
  const v = (window as OrderPage).__erpLastMutationVersion;
  return typeof v === 'number' && isFinite(v) ? v : null;
}

export function showError(msg: string | null | undefined): void {
  const box = document.getElementById('erp-stage-override-error');
  if (!box) return;
  box.textContent = msg || '';
  box.classList.toggle('d-none', !msg);
}

// 열린 AS(접수 · 처리 중)가 이번 변경에 걸리는가 — 일괄은 'AS 주문도 함께' 체크, 주문 화면은 AS 배지(data-erp-as-status).
function openAsInScope(): boolean {
  const includeAsRow = document.getElementById('erp-stage-override-include-as-row');
  if (includeAsRow && !includeAsRow.classList.contains('d-none')) {
    const includeAsEl = document.getElementById('erp-stage-override-include-as') as HTMLInputElement | null;
    return !!(includeAsEl && includeAsEl.checked);
  }
  return !!document.querySelector('[data-erp-as-status="AS_RECEIVED"], [data-erp-as-status="AS"]');
}

export function syncModeHint(): void {
  const fromEl = document.getElementById('erp-stage-override-from');
  const toEl = document.getElementById('erp-stage-override-to') as HTMLSelectElement | null;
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
    // 본 단계로 옮기는데 열린 AS 가 있으면 단계만 옮기고 AS 표시는 남는다고 미리 알린다.
    else if (openAsInScope()) msg = warn.getAttribute('data-warning-as-kept') || '';
    warn.textContent = msg;
    warn.classList.toggle('d-none', !msg);
  }
}
