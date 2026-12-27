/** 저장 상태 표시와 자동 저장 멈춤 · 다시 켜기. */
import { chip } from '../save/status';
import { els } from './els';
import { updateDividerState } from './form-layout';
import { currentSheet } from './history';
import { canSave, hydrated } from './load';
import { pendingKnown, queuedStateOf } from './pending';
import { lastSaveAuto, lastSavedAt, saveFailed, saveInFlight } from './save';
import { wiz } from './state';

export let autosaveStopped = false; // 자동 저장이 실패해서 멈췄다. 사람이 저장 단추를 눌러야 다시 켜진다
let autosaveStopReason = ''; // 멈춘 까닭. 띠에 그대로 보인다

export function updateSaveState(): void {
  if (els.autosaveBanner) {
    // 알림은 몇 초 뒤 사라져 모르고 계속 그리게 된다. 그래서 멈춰 있는 동안 늘 보이는 띠로 알린다.
    els.autosaveBanner.hidden = !autosaveStopped;
    if (els.autosaveBannerReason) { els.autosaveBannerReason.textContent = autosaveStopReason || ''; }
  }
  renderSaveStatus();
  if (!els.saveBtn) { return; }
  els.saveBtn.classList.toggle('dws-dirty', !!wiz.dirty);
  els.saveBtn.textContent = wiz.dirty ? '저장 *' : '저장';
}

/** 머리 줄의 저장 상태를 지금 시트에 맞춘다. 글은 `save/status.ts` 의 `chip` 이 정한다.
    자동 저장한 것과 전달 대기함에 넣은 것은 다르므로 갈라서 말한다. */
export function renderSaveStatus(): void {
  const el = els.saveStatus;
  if (!el) { return; }
  if (!canSave) { el.hidden = true; return; }
  // 고칠 때마다 불린다. 저장 중 · 실패 · 고침이면 그것부터 말하므로, 시트를 통째로 읽는 지문은 재지 않는다.
  const busy = saveInFlight || saveFailed || wiz.dirty;
  const q = busy ? { queued: false, at: '', fresh: true } : queuedStateOf(currentSheet());
  const c = chip({
    canSave: canSave, saving: saveInFlight, failed: saveFailed, dirty: wiz.dirty,
    paused: autosaveStopped || wiz.autosaveSuspended, savedAt: lastSavedAt, savedAuto: lastSaveAuto,
    queued: q.queued, queuedAt: q.at, queuedFresh: q.fresh, now: new Date(),
    // 막 연 창에는 저장한 때가 없지만, 불러온 시트는 이미 서버에 있다.
    boxKnown: pendingKnown, onServer: hydrated && !!currentSheet()
  });
  el.hidden = !c.label;
  el.textContent = c.label;
  el.title = c.title || c.label;   // 좁은 화면에서 글이 잘려도 마우스를 올리면 다 보인다
  ['saving', 'failed', 'paused', 'dirty', 'saved', 'queued', 'stale', 'none'].forEach(function (k) {
    el.classList.toggle('dws-save-status-' + k, k === c.kind);
  });
}

/** 자동 저장을 멈추고 까닭을 띠로 보인다. 사람이 저장에 성공하거나 도면을 다시 불러오면 풀린다. */
export function stopAutosave(reason: string): void {
  autosaveStopped = true;
  autosaveStopReason = reason || '';
  updateSaveState();
}

/** 멈춘 자동 저장을 다시 켠다. 지금 화면이 서버와 같다는 것을 안 때에만 부른다. */
export function resumeAutosave(): void {
  if (!autosaveStopped && !autosaveStopReason) { return; }
  autosaveStopped = false;
  autosaveStopReason = '';
  updateSaveState();
}

/** 저장할 권한이 없으면 고치는 단추와 칸을 모두 막고 '열람 전용' 띠를 보인다. */
export function applyPermissions(): void {
  document.querySelectorAll<HTMLElement>('.dws-edit-ctl').forEach(function (el) {
    if (canSave) { el.classList.remove('dws-disabled'); if ('disabled' in el) { el.disabled = false; } }
    else { el.classList.add('dws-disabled'); if ('disabled' in el) { el.disabled = true; } }
  });
  if (els.fileInput) { els.fileInput.disabled = !canSave; }
  els.readonlyBanner.hidden = canSave;
  updateDividerState();
}
