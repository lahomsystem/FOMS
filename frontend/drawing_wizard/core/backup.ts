// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 저장하지 못한 것을 이 브라우저에 남겼다 되살리기. */
import { ORDER_ID } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { renderForm } from './form';
import { resetAllHistories } from './history';
import { canSave, hydrated } from './load';
import { updateSaveState } from './save-status';
import { normalizeState } from './saved-shape';
import { deselect, rebuildAnno } from './selection';
import { renderProducts } from './side-lists';
import { wiz } from './state';
import { renderTabs } from './tabs';
import { toast } from './toast';

const BACKUP_DEBOUNCE_MS = 2000; // 로컬 비상 백업 디바운스(2초)
const BACKUP_MAX_CHARS = 4 * 1024 * 1024; // 로컬 백업 상한(약 4MB) — 넘으면 백업 생략
let backupTimer = null; // 로컬 백업 디바운스 타이머

export function markDirty() { wiz.dirty = true; wiz.userDirty = true; updateSaveState(); scheduleBackup(); emitCore('change'); }

/* ---- 로컬 비상 백업(브라우저 localStorage) --------------------------------
   서버 저장 전에 탭이 죽어도 작업을 되살리도록, 변경 2초 뒤 시트 전체를 이 브라우저에 적어 둔다.
   서버 저장 성공 시 지운다. 열람 전용(canSave=false)이면 백업·복원 모두 하지 않는다. */
function backupKey() { return 'dws-backup:' + String(ORDER_ID || ''); }

function scheduleBackup() {
  if (!canSave || !hydrated) { return; }
  if (backupTimer) { clearTimeout(backupTimer); }
  backupTimer = setTimeout(writeBackup, BACKUP_DEBOUNCE_MS);
}

function writeBackup() {
  backupTimer = null;
  if (!canSave || !hydrated || !wiz.dirty) { return; }
  try {
    const raw = JSON.stringify({ ts: Date.now(), base_updated_at: wiz.baseUpdatedAt, sheets: wiz.state.sheets });
    if (raw.length > BACKUP_MAX_CHARS) { return; }   // 너무 크면 생략(저장소 한도 초과 방지)
    window.localStorage.setItem(backupKey(), raw);
  } catch (e) { /* 사생활 보호 모드·저장소 가득 참 — 백업만 포기하고 작업은 계속 */ }
}

export function clearBackup() {
  if (backupTimer) { clearTimeout(backupTimer); backupTimer = null; }
  try { window.localStorage.removeItem(backupKey()); } catch (e) { /* 무시 */ }
}

function readBackup() {
  try {
    const raw = window.localStorage.getItem(backupKey());
    if (!raw) { return null; }
    const b = JSON.parse(raw);
    if (!b || !b.sheets || !b.sheets.length) { return null; }
    return b;
  } catch (e) { return null; }
}

export function hhmm(d) {
  function two(n) { return (n < 10 ? '0' : '') + n; }
  return two(d.getHours()) + ':' + two(d.getMinutes());
}

/** 로드 직후 1회: 서버 내용과 다른 백업이 있으면 복원 배너를 띄운다(막지 않는 배너). */
export function offerBackupRestore() {
  if (!els.restoreBanner) { return; }
  els.restoreBanner.hidden = true;
  if (!canSave) { return; }
  const b = readBackup();
  if (!b) { return; }
  let same = false;
  try { same = JSON.stringify(b.sheets) === JSON.stringify(wiz.state.sheets); } catch (e) { same = false; }
  if (same) { clearBackup(); return; }   // 서버와 같으면 되살릴 것이 없다
  const d = new Date(b.ts || Date.now());
  if (els.restoreText) {
    els.restoreText.textContent = '저장되지 않은 작업이 있습니다 (' + (d.getMonth() + 1) + '/' + d.getDate() + ' ' + hhmm(d) + ')';
  }
  els.restoreBanner.hidden = false;
}

/** 복원: 백업 시트를 불러와 dirty 로 표시(저장은 사람이 하거나 자동 저장이 한다). */
function restoreBackup() {
  const b = readBackup();
  if (els.restoreBanner) { els.restoreBanner.hidden = true; }
  if (!b || !canSave) { return; }
  wiz.state = normalizeState({ v: 1, sheets: b.sheets });
  wiz.current = 0;
  resetAllHistories();   // 백업 복원 = 상태 통째 교체 → 시트별 이력 전부 초기화
  deselect();
  renderProducts();
  renderTabs();
  renderForm();
  rebuildAnno();
  markDirty();
  toast('저장되지 않은 작업을 복원했습니다. 저장 버튼을 눌러 서버에 반영하세요.');
}

function discardBackup() {
  clearBackup();
  if (els.restoreBanner) { els.restoreBanner.hidden = true; }
}
