/** 저장하지 못한 것을 이 브라우저에 남겼다 되살리기. */
import { ORDER_ID } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { renderForm } from './form';
import { resetAllHistories } from './history';
import { canSave, hydrated } from './load';
import type { RawSheet } from './raw-types';
import { updateSaveState } from './save-status';
import { normalizeState } from './saved-shape';
import { deselect, rebuildAnno } from './selection';
import { renderProducts } from './side-lists';
import { wiz } from './state';
import { renderTabs } from './tabs';
import { toast } from './toast';

/** 이 브라우저에 남긴 것. */
interface Backup { ts?: number; sheets: RawSheet[] }

const BACKUP_DEBOUNCE_MS = 2000; // 손을 멈추고 이만큼 지나면 남긴다
const BACKUP_MAX_CHARS = 4 * 1024 * 1024; // 이보다 크면 남기지 않는다. 브라우저가 받아 주는 크기를 넘긴다
let backupTimer: number | null = null;

/** 사람이 고쳤다고 적는다. 저장 단추를 켜고, 이 브라우저에 남길 채비를 하고, 다른 조각에 알린다. */
export function markDirty(): void { wiz.dirty = true; wiz.userDirty = true; updateSaveState(); scheduleBackup(); emitCore('change'); }

/*
 * 서버에 저장하기 전에 탭이 죽어도 되살릴 수 있게 시트를 통째로 이 브라우저에 적어 둔다.
 * 저장에 성공하면 지운다. 열람 전용이면 남기지도 되살리지도 않는다.
 */
function backupKey(): string { return 'dws-backup:' + String(ORDER_ID || ''); }

function scheduleBackup(): void {
  if (!canSave || !hydrated) { return; }
  if (backupTimer) { clearTimeout(backupTimer); }
  backupTimer = setTimeout(writeBackup, BACKUP_DEBOUNCE_MS);
}

function writeBackup(): void {
  backupTimer = null;
  if (!canSave || !hydrated || !wiz.dirty) { return; }
  try {
    const raw = JSON.stringify({ ts: Date.now(), base_updated_at: wiz.baseUpdatedAt, sheets: wiz.state.sheets });
    if (raw.length > BACKUP_MAX_CHARS) { return; }   
    window.localStorage.setItem(backupKey(), raw);
  } catch { /* 저장소가 막혔거나 가득 찼다. 남기는 것만 그만두고 그리던 일은 이어 간다 */ }
}

export function clearBackup(): void {
  if (backupTimer) { clearTimeout(backupTimer); backupTimer = null; }
  try { window.localStorage.removeItem(backupKey()); } catch { /* 저장소가 막힌 브라우저에는 남긴 것도 없다 */ }
}

/** 남긴 것을 읽는다. 없거나 읽을 수 없거나 시트가 비었으면 null 이다. */
function readBackup(): Backup | null {
  try {
    const raw = window.localStorage.getItem(backupKey());
    if (!raw) { return null; }
    const b = JSON.parse(raw) as Backup | null;
    if (!b || !b.sheets || !b.sheets.length) { return null; }
    return b;
  } catch { return null; }
}

export function hhmm(d: Date): string {
  function two(n: number): string { return (n < 10 ? '0' : '') + n; }
  return two(d.getHours()) + ':' + two(d.getMinutes());
}

/** 도면을 불러온 뒤, 이 브라우저에 남긴 것이 서버와 다르면 되살릴지 묻는 띠를 보인다. */
export function offerBackupRestore(): void {
  if (!els.restoreBanner) { return; }
  els.restoreBanner.hidden = true;
  if (!canSave) { return; }
  const b = readBackup();
  if (!b) { return; }
  let same = false;
  try { same = JSON.stringify(b.sheets) === JSON.stringify(wiz.state.sheets); } catch { same = false; }
  if (same) { clearBackup(); return; }   // 서버와 같으면 되살릴 것이 없다
  const d = new Date(b.ts || Date.now());
  if (els.restoreText) {
    els.restoreText.textContent = '저장되지 않은 작업이 있습니다 (' + (d.getMonth() + 1) + '/' + d.getDate() + ' ' + hhmm(d) + ')';
  }
  els.restoreBanner.hidden = false;
}

/** 남긴 시트로 되살리고 고친 것으로 적는다. 서버에는 사람이 저장하거나 자동 저장이 돌 때 들어간다. */
export function restoreBackup(): void {
  const b = readBackup();
  if (els.restoreBanner) { els.restoreBanner.hidden = true; }
  if (!b || !canSave) { return; }
  wiz.state = normalizeState({ v: 1, sheets: b.sheets });
  wiz.current = 0;
  resetAllHistories();   // 시트가 통째로 바뀌었으니 예전 되돌리기는 쓸 수 없다
  deselect();
  renderProducts();
  renderTabs();
  renderForm();
  rebuildAnno();
  markDirty();
  toast('저장되지 않은 작업을 복원했습니다. 저장 버튼을 눌러 서버에 반영하세요.');
}

export function discardBackup(): void {
  clearBackup();
  if (els.restoreBanner) { els.restoreBanner.hidden = true; }
}
