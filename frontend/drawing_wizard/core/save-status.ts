// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 저장 상태 표시와 자동 저장 멈춤 · 다시 켜기. */
import { els } from './els';
import { updateDividerState } from './form-layout';
import { currentSheet } from './history';
import { canSave, hydrated } from './load';
import { pendingKnown, queuedStateOf } from './pending';
import { lastSaveAuto, lastSavedAt, saveFailed, saveInFlight } from './save';
import { wiz } from './state';

export let autosaveStopped = false; // 자동 저장이 실패로 멈췄다 — 사람이 저장 버튼을 눌러야 재개
let autosaveStopReason = ''; // 멈춘 사유(배너에 그대로 보인다)

export function updateSaveState() {
  if (els.autosaveBanner) {
    // 토스트가 아니라 상시 배너로 알린다 — 5초 뒤 사라지면 사용자가 못 본 채 계속 그린다.
    els.autosaveBanner.hidden = !autosaveStopped;
    if (els.autosaveBannerReason) { els.autosaveBannerReason.textContent = autosaveStopReason || ''; }
  }
  renderSaveStatus();
  if (!els.saveBtn) { return; }
  els.saveBtn.classList.toggle('dws-dirty', !!wiz.dirty);
  els.saveBtn.textContent = wiz.dirty ? '저장 *' : '저장';
}

/** 앱바 저장 상태 칩 — 지금 시트 기준. 글은 save-status.js chip 이 정한다:
    저장 중… / 저장 실패 / 저장 안 됨(· 자동 저장 멈춤) / 전달 대기함 HH:MM / 전달본 예전 것 / 자동 저장 HH:MM / 전달본 없음.
    자동 저장과 [저장](전달 대기함에 넣기)이 같은 '저장됨' 으로 보이던 것을 가른다. 시트를 바꾸면 syncSheetSaveUi 가 다시 부른다. */
export function renderSaveStatus() {
  const el = els.saveStatus;
  if (!el) { return; }
  if (!canSave || !window.FomsSaveStatus) { el.hidden = true; return; }
  // 저장 중·실패·고침 상태면 칩이 그것부터 말하므로 전달본 지문(시트 JSON)은 재지 않는다(편집마다 불린다).
  const busy = saveInFlight || saveFailed || wiz.dirty;
  const q = busy ? { queued: false, at: '', fresh: true } : queuedStateOf(currentSheet());
  const c = window.FomsSaveStatus.chip({
    canSave: canSave, saving: saveInFlight, failed: saveFailed, dirty: wiz.dirty,
    paused: autosaveStopped || wiz.autosaveSuspended, savedAt: lastSavedAt, savedAuto: lastSaveAuto,
    queued: q.queued, queuedAt: q.at, queuedFresh: q.fresh, now: new Date(),
    // 막 연 창: 목록을 받은 뒤에는 저장 시각이 없어도 '전달본 없음'(불러온 시트는 이미 서버에 있다 — 고치면 dirty 가 먼저 말한다)
    boxKnown: pendingKnown, onServer: hydrated && !!currentSheet()
  });
  el.hidden = !c.label;
  el.textContent = c.label;
  el.title = c.title || c.label;   // 좁은 화면에서 칩 글자가 말줄임돼도 마우스를 올리면 전체 뜻
  ['saving', 'failed', 'paused', 'dirty', 'saved', 'queued', 'stale', 'none'].forEach(function (k) {
    el.classList.toggle('dws-save-status-' + k, k === c.kind);
  });
}

/** 자동 저장을 멈추고 사유를 상시 배너로 띄운다. 재개는 수동 저장 성공 또는 재로드. */
export function stopAutosave(reason) {
  autosaveStopped = true;
  autosaveStopReason = reason || '';
  updateSaveState();
}

/** 자동 저장 재개(수동 저장 성공·재로드처럼 '지금 서버와 맞다'가 확인된 시점에만). */
export function resumeAutosave() {
  if (!autosaveStopped && !autosaveStopReason) { return; }
  autosaveStopped = false;
  autosaveStopReason = '';
  updateSaveState();
}

export function applyPermissions() {
  Array.prototype.forEach.call(document.querySelectorAll('.dws-edit-ctl'), function (el) {
    if (canSave) { el.classList.remove('dws-disabled'); if ('disabled' in el) { el.disabled = false; } }
    else { el.classList.add('dws-disabled'); if ('disabled' in el) { el.disabled = true; } }
  });
  if (els.fileInput) { els.fileInput.disabled = !canSave; }
  els.readonlyBanner.hidden = canSave;
  updateDividerState();
}
