/** 대시보드가 함께 쓰는 설정과 글. */
import { offer } from '../../shell/hub';
import { attachmentsCache, attachmentsCacheAt, invalidateOrderDetailAttachments, offerAttachmentNames, orderDetailLoadGen } from './attachment-list';
import { makeGridResize } from './grid-resize';
import type { Labels } from './types';

type PageWithRole = Window & { MY_ROLE?: string | null };

const giveOldName = (name: string, value: unknown): void => offer(name, value, { forOldScripts: true });

/**
 * 로그인한 사람의 정보를 화면에서 읽어 옛 이름으로 내놓는다. 처음 열 때도, 화면을 갈아 끼운 뒤에도 부른다.
 * 역할은 화면에 적혀 있지 않으면 화면 틀이 먼저 넣어 둔 값을 그대로 둔다. 빈 값으로 덮으면 관리자에게 뜰 사유 창이 안 뜬다.
 * 나머지 셋은 화면 틀이 넣지 않는 값이라, 적혀 있지 않으면 빈 값이다.
 */
function fomsSyncErpDashboardUserGlobals(): void {
  const el = document.querySelector('.erp-dashboard');
  if (!el) return;
  giveOldName('MY_ID', el.getAttribute('data-user-id') || '');
  giveOldName('MY_TEAM', el.getAttribute('data-user-team') || '');
  giveOldName('MY_NAME', el.getAttribute('data-user-name') || '');
  if (el.hasAttribute('data-user-role')) giveOldName('MY_ROLE', el.getAttribute('data-user-role') || '');
  else if ((window as PageWithRole).MY_ROLE == null) giveOldName('MY_ROLE', '');
}

export function escapeHtml(text: unknown): string {
  if (!text) return '';
  const div = document.createElement('div');
  div.textContent = String(text);
  return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

/** 일정 카드에 보일 날짜. 시간이 있으면 뒤에 붙인다. */
export function formatScheduleDateTimeDisplay(dateStr: unknown, timeStr: unknown): string {
  const d = dateStr != null ? String(dateStr).trim() : '';
  const t = timeStr != null ? String(timeStr).trim() : '';
  if (!d || d === '-') return '-';
  return t ? `${d} ${t}` : d;
}

export function showErpToast(message: unknown, type = 'info'): void {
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

function isLabels(value: unknown): value is Labels {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function safeJsonParse(val: string | null): Labels {
  try {
    const parsed: unknown = JSON.parse(String(val || '').trim());
    return isLabels(parsed) ? parsed : {};
  } catch {
    // 표가 비었거나 깨져 있으면 저장된 영어 값을 그대로 보인다.
    return {};
  }
}

/** 저장된 값은 영어 그대로 두고 화면에만 우리말을 보인다. 두 표는 대시보드를 시작할 때 채운다. */
export const TEAM_LABELS: Labels = {};
export const STAGE_LABELS: Labels = {};
export let CAN_EDIT_ERP = false;

function readDashboardSettings(): void {
  const config = document.getElementById('erp-dashboard-config');
  Object.assign(TEAM_LABELS, safeJsonParse(config?.getAttribute('data-team-labels') ?? null));
  Object.assign(STAGE_LABELS, safeJsonParse(config?.getAttribute('data-stage-labels') ?? null));
  CAN_EDIT_ERP = document.querySelector<HTMLElement>('.erp-dashboard')?.dataset.canEditErp === 'true';
}

export function label(map: Labels, code: string | null | undefined, fallback = '-'): string {
  if (!code) return fallback;
  return map[code] || code;
}

let started = false;

/**
 * 대시보드가 있는 화면을 처음 열었을 때 한 번만 준비한다.
 * 화면을 갈아 끼울 때마다 다시 하면 시공 화면이 같은 이름으로 내놓은 함수를 덮어 버린다.
 */
export function startDashboardCore(): void {
  if (started) return;
  started = true;
  giveOldName('fomsSyncErpDashboardUserGlobals', fomsSyncErpDashboardUserGlobals);
  fomsSyncErpDashboardUserGlobals();
  readDashboardSettings();
  giveOldName('escapeHtml', escapeHtml);
  giveOldName('__attachmentsCache', attachmentsCache);
  giveOldName('__attachmentsCacheAt', attachmentsCacheAt);
  giveOldName('__orderDetailLoadGen', orderDetailLoadGen);
  offerAttachmentNames();
  giveOldName('ERPGridBoundaryResize', makeGridResize());
  giveOldName('invalidateOrderDetailAttachments', invalidateOrderDetailAttachments);
}
