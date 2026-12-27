// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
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

export function deleteSheet(i) {
  if (!canSave) { return; }
  if (wiz.state.sheets.length <= 1) { toast('최소 1개의 시트가 필요합니다.'); return; }
  if (!confirm('시트 "' + wiz.state.sheets[i].name + '"를 삭제할까요?')) { return; }
  removeSheetAt(i);
}

/** 시트 한 장을 묻지 않고 지운다(되돌리기 바 10초) — 시트 탭 ×(deleteSheet)와 왼쪽 목록 ×(deletePending)가 같이 쓴다. */
export function removeSheetAt(i) {
  if (!canSave || wiz.state.sheets.length <= 1 || !wiz.state.sheets[i]) { return; }
  const removed = wiz.state.sheets[i];
  const removedHist = sheetHistories[removed.id] || { undo: [], redo: [] };
  const wasCurrent = (i === wiz.current);
  wiz.state.sheets.splice(i, 1);
  delete sheetHistories[removed.id];   // 삭제된 시트의 이력은 버린다(되돌리기용 사본만 따로 보관)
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

/* ---- 시트 삭제 되돌리기 바(10초) ---- */
const SHEET_UNDO_MS = 10000;
let sheetUndoBar = null; // 현재 떠 있는 되돌리기 바(단일)
let sheetUndoTimer = null;
export let sheetUndoName = ''; // 되돌리기를 기다리는 지운 시트 이름 — 그동안 새 시트가 가져가면 되살릴 때 겹친다(uniqueSheetName)

export function hideSheetUndoBar() {
  if (sheetUndoTimer) { clearTimeout(sheetUndoTimer); sheetUndoTimer = null; }
  sheetUndoName = '';
  const bar = sheetUndoBar;
  sheetUndoBar = null;
  if (!bar) { return; }
  bar.classList.remove('dws-toast-show');
  setTimeout(function () { if (bar.parentNode) { bar.parentNode.removeChild(bar); } }, 240);
}

/** 삭제 직후 '되돌리기' 버튼이 달린 토스트 바를 10초 동안 띄운다. */
function showSheetUndoBar(entry) {
  hideSheetUndoBar();   // 이전 삭제의 되돌리기 기회는 새 삭제로 끝난다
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

/** 삭제한 시트를 원래 자리에 깊은 복사로 되살리고 그 시트의 실행 취소 이력도 돌려놓는다.
    다른 시트에 이미 있는 그림(같은 id)은 빼고 되살린다 — 나누기로 생긴 시트를 지우고 원래 시트에서 나누기를 되돌린 뒤
    되살리면 옮겼던 그림이 두 시트에 겹쳤다(실화면 V3). 뺐으면 그 시트 이력도 비운다(되돌리기로 다시 생기지 않게). */
function restoreDeletedSheet(entry) {
  if (!canSave || !entry) { return; }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
  const sheet = cloneSheet(entry.sheet), taken = {}, all = (sheet.objects || []).length;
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
