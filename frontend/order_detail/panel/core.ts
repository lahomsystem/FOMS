/** 대시보드가 함께 쓰는 설정과 글. */
import { offer } from '../../shell/hub';
import { __attachmentsCache, __attachmentsCacheAt, __orderDetailLoadGen, selectAttachmentCategory, openAttachmentFromCategory, invalidateOrderDetailAttachments } from './attachment-list';
import { makeGridResize } from './grid-resize';

/** Sync globals used by detail DOM (MY_ID / 팀 등) from .erp-dashboard data-* — runs on full load and fragment rebind.
 *  MY_ROLE 만: 속성이 있는 화면(주문 대시보드)은 그 값(지금 그대로), 없는 화면(생산 · 시공 · 이력 · 정산 …)은 레이아웃이 서버에서
 *  심은 값을 둔다 — 빈 값으로 덮어 관리자 사유 창(foms-admin-override.js)이 안 뜨던 것(2026-11-25 스테이징 실측). 아무도 안 심었으면 빈 값.
 *  MY_ID · MY_TEAM · MY_NAME 은 레이아웃이 심지 않는 값이라 지금 그대로(속성이 없으면 빈 값) — 셸 이동으로 온 사람과 처음 연 사람의
 *  화면이 갈리지 않게. */
function fomsSyncErpDashboardUserGlobals() {
  const el = document.querySelector('.erp-dashboard');
  if (!el) return;
  window.MY_ID = el.getAttribute('data-user-id') || '';
  window.MY_TEAM = el.getAttribute('data-user-team') || '';
  window.MY_NAME = el.getAttribute('data-user-name') || '';
  if (el.hasAttribute('data-user-role')) { window.MY_ROLE = el.getAttribute('data-user-role') || ''; }
  else if (window.MY_ROLE == null) { window.MY_ROLE = ''; }
}

export function escapeHtml(text) {
  if (!text) return '';
  const div = document.createElement('div');
  div.textContent = String(text);
  return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

/** ERP Order 일정 카드: 날짜 + 선택 시간 (structured_data.schedule.*) */
export function formatScheduleDateTimeDisplay(dateStr, timeStr) {
  const d = dateStr != null ? String(dateStr).trim() : '';
  const t = timeStr != null ? String(timeStr).trim() : '';
  if (!d || d === '-') return '-';
  return t ? `${d} ${t}` : d;
}

export function showErpToast(message, type = 'info') {
  const id = 'erp-toast-container';
  let container = document.getElementById(id);
  if (!container) {
    container = document.createElement('div');
    container.id = id;
    container.className = 'erp-toast-container';
    document.body.appendChild(container);
  }
  const toast = document.createElement('div');
  toast.className = 'erp-toast erp-toast-' + (type === 'success' || type === 'error' ? type : 'info');
  toast.textContent = String(message || '');
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transition = 'opacity 0.22s ease';
    setTimeout(() => toast.remove(), 240);
  }, 2200);
}

// === 표시용 한글 라벨(저장은 영문 코드 유지) ===
function safeJsonParse(val, fb) { try { const s = String(val || '').trim(); if (!s) return fb || {}; const o = JSON.parse(s); return (o && typeof o === 'object' && !Array.isArray(o)) ? o : (fb || {}); } catch (_) { return fb || {}; } }

const _cfg = document.getElementById('erp-dashboard-config');
export const TEAM_LABELS = _cfg ? safeJsonParse(_cfg.getAttribute('data-team-labels'), {}) : {};
export const STAGE_LABELS = _cfg ? safeJsonParse(_cfg.getAttribute('data-stage-labels'), {}) : {};
export const CAN_EDIT_ERP = (document.querySelector('.erp-dashboard')?.dataset?.canEditErp || 'false') === 'true';

export function label(map, code, fallback = '-') {
  if (!code) return fallback;
  return map[code] || code;
}

export function startDashboardCore(): void {
  offer('escapeHtml', escapeHtml, { forOldScripts: true });
  offer('__attachmentsCache', __attachmentsCache, { forOldScripts: true });
  offer('__attachmentsCacheAt', __attachmentsCacheAt, { forOldScripts: true });
  offer('__orderDetailLoadGen', __orderDetailLoadGen, { forOldScripts: true });
  offer('selectAttachmentCategory', selectAttachmentCategory, { forOldScripts: true });
  offer('openAttachmentFromCategory', openAttachmentFromCategory, { forOldScripts: true });
  offer('fomsSyncErpDashboardUserGlobals', fomsSyncErpDashboardUserGlobals, { forOldScripts: true });
          window.fomsSyncErpDashboardUserGlobals();

          // === 컬럼 폭 조절 (ERPGridBoundaryResize) ===
          offer('ERPGridBoundaryResize', makeGridResize(), { forOldScripts: true });

          offer('invalidateOrderDetailAttachments', invalidateOrderDetailAttachments, { forOldScripts: true });
}
