/** 시트를 지우고 되살리기. */
import { markDirty } from './backup';
import { els } from './els';
import { renderForm } from './form';
import { bindSheetHistory, cloneSheet, sheetHistories } from './history';
import { canSave } from './load';
import { deselect, rebuildAnno } from './selection';
import { syncProductActive } from './side-lists';
import { wiz } from './state';
import { renderTabs } from './tabs';
import { toast } from './toast';
import type { Sheet, SheetHistory } from './types';

/** 지운 시트를 되살리는 데 쓰는 것. */
interface DeletedSheet { sheet: Sheet; index: number; wasCurrent: boolean; hist: SheetHistory }

export function deleteSheet(i: number): void {
  if (!canSave) { return; }
  if (wiz.state.sheets.length <= 1) { toast('최소 1개의 시트가 필요합니다.'); return; }
  if (!confirm('시트 "' + wiz.state.sheets[i]!.name + '"를 삭제할까요?')) { return; }
  removeSheetAt(i);
}

/** 시트를 묻지 않고 지우고, 되돌릴 수 있는 알림을 10초 띄운다. 묻는 일은 부르는 쪽이 한다. */
export function removeSheetAt(i: number): void {
  if (!canSave || wiz.state.sheets.length <= 1 || !wiz.state.sheets[i]) { return; }
  const removed = wiz.state.sheets[i];
  const removedHist = sheetHistories[removed.id] || { undo: [], redo: [] };
  const wasCurrent = (i === wiz.current);
  wiz.state.sheets.splice(i, 1);
  delete sheetHistories[removed.id];
  if (wiz.current >= wiz.state.sheets.length) { wiz.current = wiz.state.sheets.length - 1; }
  else if (i < wiz.current) { wiz.current -= 1; }
  bindSheetHistory();
  deselect();
  markDirty();
  renderTabs();
  renderForm();
  rebuildAnno();
  syncProductActive();
  showSheetUndoBar({
    sheet: cloneSheet(removed),
    index: i,
    wasCurrent: wasCurrent,
    hist: { undo: removedHist.undo.slice(), redo: removedHist.redo.slice() }
  });
}

const SHEET_UNDO_MS = 10000;
let sheetUndoBar: HTMLElement | null = null; // 떠 있는 되돌리기 알림. 하나만 띄운다
let sheetUndoTimer: number | null = null;
export let sheetUndoName = ''; // 아직 되돌릴 수 있는 시트의 이름. 새 시트가 이 이름을 쓰면 되살릴 때 겹친다

export function hideSheetUndoBar(): void {
  if (sheetUndoTimer) { clearTimeout(sheetUndoTimer); sheetUndoTimer = null; }
  sheetUndoName = '';
  const bar = sheetUndoBar;
  sheetUndoBar = null;
  if (!bar) { return; }
  bar.classList.remove('dws-toast-show');
  setTimeout(function () { if (bar.parentNode) { bar.parentNode.removeChild(bar); } }, 240);
}

/** [되돌리기] 단추가 달린 알림을 10초 띄운다. */
function showSheetUndoBar(entry: DeletedSheet): void {
  hideSheetUndoBar();   // 앞서 지운 시트는 이제 되돌릴 수 없다
  sheetUndoName = String(entry.sheet.name || '').trim();
  const bar = document.createElement('div');
  bar.className = 'dws-toast dws-toast-action';
  const msg = document.createElement('span');
  msg.className = 'dws-toast-msg';
  msg.textContent = '시트 "' + String(entry.sheet.name || '도면') + '"를 삭제했습니다.';
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'dws-toast-undo-btn';
  btn.textContent = '되돌리기';
  btn.addEventListener('click', function () { restoreDeletedSheet(entry); hideSheetUndoBar(); });
  bar.appendChild(msg);
  bar.appendChild(btn);
  els.toastHost.appendChild(bar);
  sheetUndoBar = bar;
  requestAnimationFrame(function () { bar.classList.add('dws-toast-show'); });
  sheetUndoTimer = setTimeout(hideSheetUndoBar, SHEET_UNDO_MS);
}

/** 지운 시트를 되돌리기 기록과 함께 원래 자리에 되살린다. 다른 시트에 이미 있는 그림은 뺀다.
    나누기로 생긴 시트를 지우고 나누기까지 되돌렸으면 그림이 원래 시트에 돌아가 있어, 그대로 되살리면 두 시트에 겹친다.
    그림을 뺐으면 되돌리기 기록도 비운다. 남겨 두면 되돌릴 때 뺀 그림이 다시 생긴다. */
function restoreDeletedSheet(entry: DeletedSheet): void {
  if (!canSave || !entry) { return; }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
  const sheet = cloneSheet(entry.sheet), taken: Record<string, boolean> = {}, all = (sheet.objects || []).length;
  wiz.state.sheets.forEach(function (sh) { (sh.objects || []).forEach(function (o) { if (o.type === 'image') { taken[o.id] = true; } }); });
  sheet.objects = (sheet.objects || []).filter(function (o) { return !(o.type === 'image' && taken[o.id]); });
  const dup = all - sheet.objects.length;
  const idx = Math.max(0, Math.min(entry.index, wiz.state.sheets.length));
  wiz.state.sheets.splice(idx, 0, sheet);
  sheetHistories[sheet.id] = dup ? { undo: [], redo: [] } : { undo: entry.hist.undo.slice(), redo: entry.hist.redo.slice() };
  if (entry.wasCurrent) { wiz.current = idx; }
  else if (idx <= wiz.current) { wiz.current += 1; }
  bindSheetHistory();
  deselect();
  markDirty();
  renderTabs();
  renderForm();
  rebuildAnno();
  syncProductActive();
  toast(dup ? '시트를 되돌렸어요 — 다른 시트에 이미 있는 그림 ' + dup + '장은 빼고 되살렸어요' : '시트를 되돌렸습니다.');
}
