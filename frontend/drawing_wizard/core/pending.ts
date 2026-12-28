/** 전달 대기함에 넣은 도면 목록과 지우기. */
import { applyServerSigs, seedQueuedSigs, sheetSig, sheetSigs } from '../save/status';
import { dataOf, succeeded, type Answer, type Reply } from './answer';
import { hhmm } from './backup';
import { API_BASE } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { currentSheet } from './history';
import { canSave } from './load';
import { openLightbox } from './menus';
import { renderSaveStatus } from './save-status';
import { jsonFetch, serverErrorText, viewUrl } from './server';
import { wiz } from './state';
import { removeSheetAt } from './tab-delete';
import { sheetIndexById } from './tabs';
import { toast } from './toast';
import type { Sheet } from './types';

/** 전달 대기함에 넣은 그림 하나. `at` 은 넣은 때('YYYY-MM-DD HH:MM', 한국 시각)다. */
interface QueuedDrawing { key: string; sheet_id?: string; sheet_name?: string; filename?: string; at?: string; sig?: string }
type QueuedList = (QueuedDrawing | null)[];

/** 지금 시트의 전달본. `fresh` 면 넣은 뒤 고치지 않았다. */
interface QueuedState { queued: boolean; at: string; fresh: boolean }

let pendingSheetIds = new Set<string>(); // 전달본이 있는 시트
let pendingAtBySheet: Record<string, string> = {}; // 시트마다 전달본을 넣은 때
let queuedSigBySheet: Record<string, string> = {}; // 시트마다 전달본의 지문. 지금 그림의 지문과 다르면 넣은 뒤 고친 것이다
let loadedSigBySheet: Record<string, string> | null = null; // 불러온 직후의 지문. 이 창이 넣지 않은 전달본은 이것을 기준으로 삼는다
export let pendingKnown = false; // 목록을 서버에서 받았다. 받기 전에는 '전달본 없음'이라고 말하지 않는다
export let pendingNames: string[] = []; // 전달본들의 시트 이름. 지운 시트의 것도 있다. 새 시트가 같은 이름을 쓰지 않게 한다

/** 목록을 서버에서 다시 읽는다. 읽지 못하면 알던 것을 그대로 둔다. 비우면 방금 넣은 전달본도 없는 것처럼 보인다. */
export function refreshPending(): void {
  if (!els.pending || !els.pendingGrid) { return; }
  jsonFetch(API_BASE + '/drawing-wizard/pending', { headers: { 'Accept': 'application/json' } }).then(function (r: Reply<Answer<{ pending?: QueuedList }>>) {
    const got = dataOf(r);
    if (!got || !Array.isArray(got.pending)) {
      console.warn('[dws] pending', r.status);
      return;
    }
    pendingKnown = true;
    renderPending(got.pending);
    emitCore('pending');
  }, function (err: unknown) {
    console.warn('[dws] pending', err);
  });
}

function renderPending(list: QueuedList): void {
  if (!els.pending || !els.pendingGrid) { return; }
  els.pending.hidden = !list.length;
  if (els.pendingTitle) { els.pendingTitle.textContent = '저장된 도면 ' + list.length; }
  els.pendingGrid.textContent = '';
  pendingSheetIds = new Set();
  pendingAtBySheet = {};
  pendingNames = [];
  list.forEach(function (it) {
    if (!it || !it.key) { return; }
    if (it.sheet_id) { pendingSheetIds.add(it.sheet_id); pendingAtBySheet[it.sheet_id] = String(it.at || ''); }
    const name = String(it.sheet_name || it.filename || '도면');
    pendingNames.push(name.trim());
    els.pendingGrid.appendChild(pendingCell(it, name));
  });
  takeSigs(list);
  syncSheetSaveUi();
}

/** 그림 하나의 칸. 누르면 크게 보인다. */
function pendingCell(it: QueuedDrawing, name: string): HTMLButtonElement {
  const cell = document.createElement('button');
  cell.type = 'button';
  cell.className = 'dws-pending-item';
  cell.title = name + (it.at ? (' · ' + it.at) : '');
  const img = document.createElement('img');
  img.className = 'dws-pending-thumb';
  img.loading = 'lazy';
  img.alt = name;
  img.src = viewUrl(it.key);
  const nameEl = document.createElement('span');
  nameEl.className = 'dws-pending-name';
  nameEl.textContent = name;
  const atEl = document.createElement('span');
  atEl.className = 'dws-pending-at';
  atEl.textContent = it.at || '';
  cell.appendChild(img);
  cell.appendChild(nameEl);
  cell.appendChild(atEl);
  cell.appendChild(deleteMark(it.sheet_id, name));
  cell.addEventListener('click', function () { openLightbox(it.key, name); });
  return cell;
}

/** 칸 모서리의 ×. 칸이 단추라서 그 안에 단추를 또 둘 수 없어 `span` 으로 만든다. */
function deleteMark(sheetId: string | undefined, name: string): HTMLSpanElement {
  const del = document.createElement('span');
  del.className = 'dws-pending-del';
  del.textContent = '×';
  del.title = '삭제';
  del.addEventListener('click', function (e) {
    e.stopPropagation();
    if (!confirmDeleteSavedDrawing(name)) { return; }
    deletePending(sheetId, { withSheet: true });
  });
  return del;
}

/** 전달본마다 견줄 지문을 정한다. 넣을 때 서버에 남긴 지문이 있으면 그것을 쓴다. */
function takeSigs(list: QueuedList): void {
  applyServerSigs(queuedSigBySheet, list);
  if (!loadedSigBySheet) { return; }
  // 지문을 남기지 않은 전달본은 불러온 그림과 같다고 본다. 첫 목록에만 그렇게 한다. 그 뒤에 다른 창이 넣은 것은 알 수 없다.
  seedQueuedSigs(queuedSigBySheet, loadedSigBySheet, pendingSheetIds);
  loadedSigBySheet = null;
}

/** 전달본을 서버에서 지운다. `withSheet` 면 그 시트도 함께 지운다. 시트가 남아 있으면 다음에 전달할 때 옛 도면이 또 나간다. */
export function deletePending(sheetId: string | undefined, opts?: { withSheet?: boolean }): void {
  if (!sheetId) { return; }
  jsonFetch(API_BASE + '/drawing-wizard/pending/' + encodeURIComponent(sheetId), { method: 'DELETE' }).then(function (r) {
    if (succeeded(r)) { afterDelete(sheetId, !!(opts && opts.withSheet)); }
    else { toast(serverErrorText(r, '삭제하지 못했습니다.')); }
  }, function () { toast('삭제 중 오류가 발생했습니다.'); });
}

/** 서버에서 지운 전달본을 화면에서도 잊고 알린다. 목록을 다시 읽지 못해도 바로 '없음'으로 보이게 먼저 지운다. */
function afterDelete(sheetId: string, withSheet: boolean): void {
  delete queuedSigBySheet[sheetId];
  pendingSheetIds.delete(sheetId);
  delete pendingAtBySheet[sheetId];
  syncSheetSaveUi();
  const at = withSheet ? sheetIndexById(sheetId) : -1;
  if (at >= 0 && wiz.state.sheets.length > 1) { removeSheetAt(at); }   // 시트를 지웠다는 알림은 이 함수가 띄운다
  else if (at >= 0) { toast('전달본을 지웠어요. 시트가 하나뿐이라 시트는 남겼어요.'); }
  else if (withSheet) { toast('도면을 지웠어요.'); }
  else { toast('전달본을 지웠어요. 시트 그림은 그대로예요.'); }
  refreshPending();
}

/** 도면 오른쪽 위의 '전달본 지우기' 단추. 지금 시트에 전달본이 있고 저장할 권한이 있을 때만 보인다. */
export function updateDeleteSavedBtn(): void {
  if (!els.delSavedBtn) { return; }
  const cs = currentSheet();
  const show = !!(canSave && cs && cs.id && pendingSheetIds.has(cs.id));
  els.delSavedBtn.hidden = !show;
}

/** 시트의 전달본 상태. 견줄 지문이 없으면(다른 창이 나중에 넣었으면) 고치지 않은 것으로 본다. */
export function queuedStateOf(cs: Sheet | null | undefined): QueuedState {
  if (!cs || !cs.id || !pendingSheetIds.has(cs.id)) { return { queued: false, at: '', fresh: true }; }
  const sig = queuedSigBySheet[cs.id];
  const fresh = sig == null ? true : (sheetSig(cs) === sig);
  return { queued: true, at: pendingAtBySheet[cs.id] || '', fresh: fresh };
}

/** 이 창에서 전달본을 넣었다고 적는다. 목록을 다시 읽기 전에도 저장 상태가 맞게 보인다. */
export function noteQueued(sheet: Sheet | null | undefined, sig: string): void {
  if (!sheet || !sheet.id) { return; }
  const d = new Date();
  pendingSheetIds.add(sheet.id);
  pendingAtBySheet[sheet.id] = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2) + ' ' + hhmm(d);
  if (sig) { queuedSigBySheet[sheet.id] = sig; }
}

/** 방금 불러온 시트들의 지문을 잰다. 화면이 칸을 스스로 채우기 전에 불러야 한다. 다시 불러오면 알던 것은 버린다. */
export function rememberLoadedSheets(): void {
  queuedSigBySheet = {};
  pendingKnown = false;
  loadedSigBySheet = sheetSigs(wiz.state.sheets);
}

/** 시트나 전달본이 바뀌면 전달본 지우기 단추와 저장 상태를 지금 시트에 맞춘다. */
export function syncSheetSaveUi(): void {
  updateDeleteSavedBtn();
  renderSaveStatus();
}

/** 전달본만 지울 때 묻는다. */
export function confirmDeleteQueued(name: string): boolean {
  return confirm("'" + String(name || '도면') + "' 전달본을 전달 대기함에서 지울까요?\n시트 그림은 그대로 남아요. 지운 전달본은 되돌릴 수 없어요.");
}

/** 전달본과 시트를 함께 지울 때 묻는다. */
function confirmDeleteSavedDrawing(name: string): boolean {
  return confirm("'" + String(name || '도면') + "' 도면을 지울까요?\n전달본과 시트가 함께 지워져요.");
}

/** 왼쪽의 저장된 도면 목록을 접고 편다. */
export function togglePending(): void {
  if (!els.pending) { return; }
  const collapsed = els.pending.classList.toggle('dws-pending-collapsed');
  if (els.pendingToggle) {
    els.pendingToggle.textContent = collapsed ? '▸' : '▾';
    els.pendingToggle.title = collapsed ? '저장된 도면 펼치기' : '저장된 도면 접기';
    els.pendingToggle.setAttribute('aria-label', els.pendingToggle.title);
  }
}
