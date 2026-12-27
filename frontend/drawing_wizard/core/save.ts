/** 저장 단추와 자동 저장. */
import { open as openSendPopup } from '../save/send';
import { allQueuedToast, sheetSig } from '../save/status';
import { keep, skipNote } from '../sheet/blank';
import { splitDupIds } from '../sheet/ids';
import { succeeded, type Answer, type Reply } from './answer';
import { clearBackup } from './backup';
import { API_BASE } from './config';
import { els } from './els';
import { currentSheet } from './history';
import { canSave, handleConflict, hydrated, loadFailed, type ConflictAnswer } from './load';
import { memoryLabelsChanged } from './part-memory';
import { isDrawingPen } from './pen-draw';
import { noteQueued, refreshPending } from './pending';
import { reviewSheets, showReview } from './review';
import { newObjId } from './rules';
import { autosaveStopped, renderSaveStatus, resumeAutosave, stopAutosave, updateSaveState } from './save-status';
import { serializeState } from './saved-shape';
import { rebuildAnno } from './selection';
import { jsonFetch, reloadIfSheetsLocked, serverErrorText } from './server';
import { shapeDrawActive } from './shape-draw';
import { eachSheetToBlob, finishTyping, postSheetPngBlob, saveSheetPng, type SheetsResult } from './sheet-png';
import { wiz } from './state';
import { switchSheet } from './tabs';
import { editCtx, editingTextarea } from './text-edit';
import { failureText, toast } from './toast';
import type { Sheet } from './types';

/** 저장하고 받는 것. */
interface SavedData {
  updated_at?: string | null;
  /** 시공이 끝난 주문에서 서버가 지킨 시트와 버린 시트. */
  sheet_lock?: { kept?: unknown[]; dropped?: unknown[] } | null;
}
type SaveAnswer = Answer<SavedData> & ConflictAnswer;
type SaveReply = Reply<SaveAnswer>;
/** 검수 메모 묶음. `reviewSheets` 가 만들고 `showReview` 가 보인다. */
type Memos = ReturnType<typeof reviewSheets>;

export let saveInFlight = false; // 저장 요청이 나가 있다. 겹쳐 저장하지 않게 막는다

export let saveFailed = false; // 마지막 저장이 실패했다. 다음에 성공하면 풀린다
export let lastSavedAt: Date | null = null; // 마지막으로 저장한 때
export let lastSaveAuto = false; // 그 저장이 자동 저장이었는지

let autoConflictWarned = false; // 자동 저장이 남의 저장과 부딪쳤다고 이미 알렸다. 저장에 성공하면 풀린다

/** 저장할 수 있는 때인지. 불러오지 못한 상태와 빈 상태는 서버에 쓰지 않는다. `quiet` 면 까닭을 알리지 않는다. */
function readyToSave(quiet: boolean): boolean {
  if (!canSave || saveInFlight) { return false; }
  if (!hydrated) {
    if (!quiet) {
      toast(loadFailed
        ? '불러오기에 실패했습니다. 새로고침해 다시 불러와 주세요.'
        : '도면을 불러오는 중입니다. 잠시 후 저장해 주세요.', undefined);
    }
    return false;
  }
  if (!wiz.state.sheets.length) {
    if (!quiet) { toast('저장할 도면이 없습니다. 제품을 선택해 도면을 먼저 만드세요.', undefined); }
    return false;
  }
  return true;
}

function putState(auto: boolean): Promise<SaveReply> {
  const body = { state: serializeState(), base_updated_at: wiz.baseUpdatedAt, auto: auto };
  els.saveBtn.disabled = true;
  return jsonFetch(API_BASE + '/drawing-wizard', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  });
}

/** 서버가 저장한 때를 적어 둔다. 서버가 잠긴 시트를 지켜 화면을 다시 불러오기로 했으면 참이다. */
function takeSavedTime(r: SaveReply): boolean {
  const saved = r.data.data;
  wiz.baseUpdatedAt = (saved && saved.updated_at) || wiz.baseUpdatedAt;
  return reloadIfSheetsLocked(saved && saved.sheet_lock);
}

function markSaved(auto: boolean): void {
  wiz.dirty = false;
  wiz.userDirty = false;
  saveFailed = false;
  lastSavedAt = new Date();
  lastSaveAuto = auto;
  clearBackup();   // 서버에 들어갔으니 이 브라우저에 남긴 것은 지운다
}

/** 저장이 끝나 단추를 다시 누를 수 있게 한다. */
function finishSave(): void {
  els.saveBtn.disabled = false;
  saveInFlight = false;
  renderSaveStatus();
}

export function save(opts?: { auto?: boolean }): Promise<boolean> {
  const auto = !!opts && opts.auto === true;
  if (!readyToSave(auto)) { return Promise.resolve(false); }
  if (!auto) { finishTyping(); }   // 자동 저장은 적고 있는 칸을 건드리지 않는다
  if (splitDupIds(wiz.state.sheets, newObjId)) {
    rebuildAnno();   // 겹친 그림에 새 id 를 주었으니 화면의 노드도 다시 만든다
  }
  saveInFlight = true;
  renderSaveStatus();
  const sheet = currentSheet()!;   // 그림을 굽는 동안 다른 시트로 옮겨도 이 시트를 가리킨다
  const memos = auto ? null : reviewSheets([sheet]);   // 보인 메모의 이름도 이 저장에 실리도록 본문보다 먼저 한다
  return putState(auto).then(function (r) {
    if (succeeded(r)) { return afterSave(r, sheet, memos, auto); }
    saveFailed = true;
    finishSave();
    if (r.status === 409) { afterConflict(r.data, auto); } else { afterRefusal(r, auto); }
    return false;
  }, function (err: unknown) {
    saveFailed = true;
    finishSave();
    console.warn('[dws] save', err);
    if (!auto) { toast(failureText('저장 실패', null), { error: true, retry: function () { save(); } }); }
    return false;
  });
}

function afterSave(r: SaveReply, sheet: Sheet, memos: Memos | null, auto: boolean): boolean | Promise<boolean> {
  if (takeSavedTime(r)) { return false; }
  markSaved(auto);
  memoryLabelsChanged();   // 저장된 이름표를 그림 종류 기억에 맞춘다
  autoConflictWarned = false;
  if (!auto) {
    // 사람이 눌러 성공했으면 서버와 같다. 멈췄던 자동 저장을 다시 켠다.
    wiz.autosaveSuspended = false;
    resumeAutosave();
  }
  updateSaveState();
  if (auto) {
    finishSave();
    return true;   // 자동 저장은 그림을 굽지 않는다
  }
  // 저장 단추를 다시 켜고 알리는 일은 `saveSheetPng` 가 한다.
  return saveSheetPng(sheet).then(function (queued) {
    saveInFlight = false;
    renderSaveStatus();
    refreshPending();
    showReview(memos);
    return queued;   // 거짓이면 보내기 창이 이 시트를 전달하지 않는다
  });
}

/** 남이 먼저 저장했다. 자동 저장이면 조용히 되풀이하지 않게 멈추고, 사람이 눌렀으면 어느 쪽을 남길지 묻는다. */
function afterConflict(answer: ConflictAnswer, auto: boolean): void {
  if (!auto) { handleConflict(answer); return; }
  stopAutosave('다른 사용자가 먼저 저장했습니다.');
  if (!autoConflictWarned) {
    autoConflictWarned = true;
    toast('자동 저장 충돌 — 다른 사용자가 저장했습니다. 수동 저장으로 확인하세요.', undefined);
  }
}

/** 서버가 저장을 거절했다. 자동 저장이 같은 실패를 되풀이하는 동안 모르고 그리지 않게, 멈추고 띠로 알린다. */
function afterRefusal(r: SaveReply, auto: boolean): void {
  if (auto) { stopAutosave(serverErrorText(r, ('저장 실패 (' + r.status + ')'))); }
  toast(failureText('저장 실패', r), { error: true, retry: function () { save(); } });
}

/** 사람이 고친 것이 있고 지금 저장해도 되는지. */
function wantsAutosave(): boolean {
  return hydrated && wiz.userDirty && !wiz.autosaveSuspended && !autosaveStopped
    && wiz.dirty && canSave && !saveInFlight && wiz.state.sheets.length > 0;
}

/** 글을 적거나, 긋거나, 끄는 중인지. 펜을 들고만 있는 것은 아니다. */
function handsBusy(): boolean {
  return !!(editingTextarea || editCtx || isDrawingPen || shapeDrawActive || wiz.dragActive);
}

/** 때마다 불려, 고친 것이 있고 손이 쉬고 있을 때만 조용히 저장한다. */
export function tickAutosave(): void {
  if (wantsAutosave() && !handsBusy()) { save({ auto: true }); }
}

/** 도면을 한 번 저장하고, 모든 시트를 차례로 그림으로 구워 전달 대기함에 넣는다. 저장하지 못했으면 null 이다. */
export function saveAll(): Promise<SheetsResult | null> {
  if (!readyToSave(false)) { return Promise.resolve(null); }
  finishTyping();
  saveInFlight = true;
  renderSaveStatus();
  const origIdx = wiz.current;
  els.saveBtn.disabled = true;
  if (els.saveAllBtn) { els.saveAllBtn.disabled = true; }
  const memos = reviewSheets(wiz.state.sheets);
  return putState(false).then(function (r) {
    if (succeeded(r)) { return afterSaveAll(r, origIdx, memos); }
    saveFailed = true;
    finishSaveAll();
    if (r.status === 409) { handleConflict(r.data); }
    else { toast(failureText('일괄 저장 실패', r), { error: true, retry: saveAll }); }
    return null;
  }, function (err: unknown) {
    saveFailed = true;
    finishSaveAll();
    console.warn('[dws] save-all', err);
    toast(failureText('일괄 저장 실패', null), { error: true, retry: saveAll });
    return null;
  });
}

function afterSaveAll(r: SaveReply, origIdx: number, memos: Memos): Promise<SheetsResult> | null {
  if (takeSavedTime(r)) { finishSaveAll(); return null; }
  markSaved(false);
  autoConflictWarned = false;
  updateSaveState();
  // 그림이 없는 빈 시트는 굽지 않고 전달 대기함에도 넣지 않는다.
  const keepIds = keep(wiz.state.sheets).map(function (s) { return s.id; });
  const blankNote = skipNote(wiz.state.sheets);
  return eachSheetToBlob(queueSheet, '일괄 저장', keepIds).then(function (res) {
    switchSheet(origIdx);
    finishSaveAll();
    refreshPending();
    const msg = allQueuedToast(res.ok, res.total, res.fail);
    if (res.fail.length) { toast(msg, { error: true, retry: saveAll }); } else if (res.total) { toast(msg, undefined); }
    if (blankNote) { toast(blankNote, undefined); }
    showReview(memos);
    return res;
  });
}

/** 구운 그림을 전달 대기함에 넣고, 넣을 때의 지문을 적어 둔다. 나중에 고쳤는지를 이것으로 안다. */
function queueSheet(blob: Blob, s: Sheet): Promise<void> {
  const sig = sheetSig(s);
  return postSheetPngBlob(blob, s, sig).then(function () { noteQueued(s, sig); });
}

/** 전달본과 달라진 다른 시트를 구워 전달 대기함에 넣고, 보던 시트로 돌아온다. 도면 저장은 부른 쪽이 먼저 한다. */
export function queueSheets(ids: string[] | null | undefined): Promise<SheetsResult> {
  if (!canSave || saveInFlight || !ids || !ids.length) { return Promise.resolve({ ok: 0, fail: [], total: 0 }); }
  saveInFlight = true;
  els.saveBtn.disabled = true;
  if (els.saveAllBtn) { els.saveAllBtn.disabled = true; }
  const origIdx = wiz.current;
  return eachSheetToBlob(queueSheet, '바뀐 시트 넣는 중', ids).then(function (res) {
    switchSheet(origIdx);
    finishSaveAll();
    refreshPending();
    return res;
  }, function (err: unknown) {
    console.warn('[dws] queue-sheets', err);
    switchSheet(origIdx);
    finishSaveAll();
    return { ok: 0, fail: ids.slice(), total: ids.length };
  });
}

function finishSaveAll(): void {
  saveInFlight = false;
  els.saveBtn.disabled = false;
  if (els.saveAllBtn) { els.saveAllBtn.disabled = false; }
  renderSaveStatus();
}

/** [저장] · [일괄 저장]을 누르면 같이 할 일을 고르는 창을 띄운다. 띄우지 못했으면 거짓이고, 부른 쪽이 바로 저장한다. */
export function openSaveSend(kind: 'one' | 'all'): boolean { return !!openSendPopup(kind); }
