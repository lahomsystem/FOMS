// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 저장 단추와 자동 저장. */
import { clearBackup } from './backup';
import { API_BASE } from './config';
import { els } from './els';
import { currentSheet } from './history';
import { canSave, handleConflict, hydrated, loadFailed } from './load';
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
import { eachSheetToBlob, postSheetPngBlob, saveSheetPng } from './sheet-png';
import { wiz } from './state';
import { switchSheet } from './tabs';
import { commitActiveEdit, editCtx, editingTextarea } from './text-edit';
import { failureText, toast } from './toast';

/* 저장 조율 상태 (자동 저장 · 저장+전달 원클릭 공용) */
export let saveInFlight = false; // 저장 요청 진행 중(중복 저장·자동 저장 억제)

export let saveFailed = false; // 마지막 저장이 실패했다(상태 칩 '저장 실패' — 다음 성공 시 해제)
export let lastSavedAt = null; // 마지막 저장 성공 시각(Date) — 상태 칩 '자동 저장 HH:MM' 등(save-status.js chip)
export let lastSaveAuto = false; // 그 저장이 자동 저장(45초)이었나 — [저장]·[일괄 저장]이면 false

let autoConflictWarned = false; // 자동 저장 409 경고 1회성 플래그(성공 시 해제)

export function save(opts) {
  opts = opts || {};
  const auto = opts.auto === true;
  if (!canSave || saveInFlight) { return Promise.resolve(false); }
  if (!hydrated) {   // 못 불러온 상태를 서버에 써 넣지 않는다(로드 성공 여부로만 판정 — 내용 기반 차단 아님)
    if (!auto) {
      toast(loadFailed
        ? '불러오기에 실패했습니다. 새로고침해 다시 불러와 주세요.'
        : '도면을 불러오는 중입니다. 잠시 후 저장해 주세요.');
    }
    return Promise.resolve(false);
  }
  if (!wiz.state.sheets.length) {
    if (!auto) { toast('저장할 도면이 없습니다. 제품을 선택해 도면을 먼저 만드세요.'); }
    return Promise.resolve(false);
  }
  if (!auto) {
    // 수동 저장만 활성 편집을 커밋·blur(자동 저장은 폼 셀 포커스/캐럿을 방해하지 않음).
    if (commitActiveEdit) { commitActiveEdit(); }
    if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
  }
  if (window.FomsSheetIds && window.FomsSheetIds.splitDupIds(wiz.state.sheets, newObjId)) {
    rebuildAnno();   // 저장 전 한 번 더 — 겹친 그림 id 를 떼고 화면 노드도 새 id 로 다시 만든다(선택은 남은 노드만 되살린다)
  }
  saveInFlight = true;
  renderSaveStatus();   // '저장 중…'
  const sheet = currentSheet();   // 저장 시점 시트 참조(비동기 PNG 단계 동안 고정)
  const memos = auto ? null : reviewSheets([sheet]);   // 본문 전에 — 보인 메모 key 가 이 저장에 같이 실린다
  const body = { state: serializeState(), base_updated_at: wiz.baseUpdatedAt, auto: auto };
  els.saveBtn.disabled = true;
  return jsonFetch(API_BASE + '/drawing-wizard', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }).then(function (r) {
    if (r.status === 200 && r.data && r.data.success) {
      wiz.baseUpdatedAt = (r.data.data && r.data.data.updated_at) || wiz.baseUpdatedAt;
      if (reloadIfSheetsLocked(r.data.data && r.data.data.sheet_lock)) { return false; }
      wiz.dirty = false;
      wiz.userDirty = false;
      saveFailed = false;
      lastSavedAt = new Date();
      lastSaveAuto = auto;   // 칩: 자동 저장이면 '자동 저장 HH:MM', [저장]이면 이 시트 전달본 기준
      clearBackup();   // 서버에 반영됐다 — 로컬 비상 백업은 더 필요 없다
      memoryLabelsChanged();   // 저장된 이름표를 그림 종류 기억에 맞춘다(바뀐 줄만 보낸다)
      autoConflictWarned = false;   // 저장 성공 → 다음 충돌 시 다시 1회 경고 허용
      if (!auto) {
        // 사람이 눌러 성공했다 = 서버와 맞다. 자동 저장을 다시 켠다(멈춤·억제 모두 해제).
        wiz.autosaveSuspended = false;
        resumeAutosave();
      }
      updateSaveState();
      if (auto) {
        els.saveBtn.disabled = false;
        saveInFlight = false;
        renderSaveStatus();
        return true;   // 자동 저장: PNG 도면 탭 갱신 생략, 조용히 성공
      }
      // 수동 저장: 상태 확정 후 PNG 를 도면 탭에 반영(버튼 재활성·토스트는 내부에서).
      return saveSheetPng(sheet).then(function (queued) {
        saveInFlight = false;
        renderSaveStatus();
        refreshPending();   // 전달 대기함에 새 시트 반영 → 미리보기 패널 갱신
        showReview(memos);
        return queued === true;   // 저장 창(save-send.js)이 대기함에 못 넣은 시트를 전달하지 않게
      });
    }
    els.saveBtn.disabled = false;
    saveInFlight = false;
    saveFailed = true;
    renderSaveStatus();
    if (r.status === 409) {
      if (auto) {
        // 자동 저장은 여기서 멈춘다. 예전에는 dirty 를 유지한 채 45초마다 같은 실패를
        // 무한 반복했고 토스트는 첫 1회뿐이라 사용자가 알아채지 못했다.
        stopAutosave('다른 사용자가 먼저 저장했습니다.');
        if (!autoConflictWarned) {
          autoConflictWarned = true;
          toast('자동 저장 충돌 — 다른 사용자가 저장했습니다. 수동 저장으로 확인하세요.');
        }
        // dirty 유지(이미 true) — 수동 저장으로 충돌을 확인하도록 둔다.
      } else {
        handleConflict(r.data);
      }
    } else {
      const failText = serverErrorText(r, ('저장 실패 (' + r.status + ')'));
      if (auto) {
        // 2026-09-08 주문 5193: CSRF 403 으로 자동 저장이 80여 회 연속 실패하는 동안
        // 두 사람이 2시간 그림을 그렸다. 반복 실패는 멈추고 상시 배너로 알린다.
        stopAutosave(failText);
      }
      toast(failureText('저장 실패', r), { error: true, retry: function () { save(); } });
    }
    return false;
  }, function (err) {
    els.saveBtn.disabled = false;
    saveInFlight = false;
    saveFailed = true;
    renderSaveStatus();
    console.warn('[dws] save', err);
    if (!auto) { toast(failureText('저장 실패', null), { error: true, retry: function () { save(); } }); }
    return false;
  });
}

/** 자동 저장 틱: 안전 조건을 모두 만족할 때만 조용히 저장(수동 저장 동작 불변). */
export function tickAutosave() {
  if (!hydrated || !wiz.userDirty || wiz.autosaveSuspended || autosaveStopped) { return; }   // 로드 완료 + 사용자 변경 + 충돌 미억제 + 실패로 멈추지 않았을 때만
  if (!wiz.dirty || !canSave || saveInFlight) { return; }
  if (!wiz.state.sheets.length) { return; }          // 빈 상태(시트 0개)는 저장 대상 없음
  if (editingTextarea || editCtx) { return; }   // 주석 텍스트 편집 중이면 보류
  if (isDrawingPen || shapeDrawActive) { return; }   // 펜·지우개 스트로크/도형 초안 진행 중이면 보류(도구 모드는 무관 — 펜 모드에서도 자동 저장)
  if (wiz.dragActive) { return; }                    // 드래그·변형 진행 중이면 보류
  save({ auto: true });
}

/**
 * 일괄 저장(X-1): state 전체 PUT 1회 → 모든 시트를 순차로 PNG 합성해 전달 대기함에 보관.
 * PUT 은 1회만(무한루프 금지). 개별 시트 PNG 실패는 스킵·집계. 완료 후 원 시트 복귀.
 */
export function saveAll() {
  if (!canSave || saveInFlight) { return Promise.resolve(null); }
  if (!hydrated) {   // save() 와 같은 계약 — 못 불러온 상태를 서버에 써 넣지 않는다
    toast(loadFailed
      ? '불러오기에 실패했습니다. 새로고침해 다시 불러와 주세요.'
      : '도면을 불러오는 중입니다. 잠시 후 저장해 주세요.');
    return Promise.resolve(null);
  }
  if (!wiz.state.sheets.length) {
    toast('저장할 도면이 없습니다. 제품을 선택해 도면을 먼저 만드세요.');
    return Promise.resolve(null);
  }
  if (commitActiveEdit) { commitActiveEdit(); }
  if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
  saveInFlight = true;
  renderSaveStatus();
  const origIdx = wiz.current;
  els.saveBtn.disabled = true;
  if (els.saveAllBtn) { els.saveAllBtn.disabled = true; }
  const memos = reviewSheets(wiz.state.sheets);
  const body = { state: serializeState(), base_updated_at: wiz.baseUpdatedAt, auto: false };
  return jsonFetch(API_BASE + '/drawing-wizard', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }).then(function (r) {
    if (!(r.status === 200 && r.data && r.data.success)) {
      saveFailed = true;
      finishSaveAll();
      if (r.status === 409) { handleConflict(r.data); }
      else { toast(failureText('일괄 저장 실패', r), { error: true, retry: saveAll }); }
      return null;
    }
    wiz.baseUpdatedAt = (r.data.data && r.data.data.updated_at) || wiz.baseUpdatedAt;
    if (reloadIfSheetsLocked(r.data.data && r.data.data.sheet_lock)) { finishSaveAll(); return null; }
    wiz.dirty = false;
    wiz.userDirty = false;
    saveFailed = false;
    lastSavedAt = new Date();
    lastSaveAuto = false;
    clearBackup();
    autoConflictWarned = false;
    updateSaveState();
    const SS = window.FomsSaveStatus, BS = window.FomsBlankSheet;
    // 그림이 없는 빈 시트는 PNG 도 전달 대기함도 만들지 않는다(blank-sheet.js, 설계서 2026-12-16-blank-drawing-sheets).
    const keepIds = BS ? BS.keep(wiz.state.sheets).map(function (s) { return s.id; }) : null;
    const blankNote = BS ? BS.skipNote(wiz.state.sheets) : '';
    // 시트마다 넣을 때의 그림 지문을 적어 둔다(칩이 시트별로 '전달 대기함 HH:MM'·'전달본 예전 것'을 가른다).
    return eachSheetToBlob(function (blob, s) {
      const sig = SS ? SS.sheetSig(s) : '';
      return postSheetPngBlob(blob, s, sig).then(function () { noteQueued(s, sig); });
    }, '일괄 저장', keepIds).then(function (res) {
      switchSheet(origIdx);
      finishSaveAll();
      refreshPending();   // 전달 대기함에 저장된 시트들 반영 → 미리보기 패널 갱신
      const msg = SS ? SS.allQueuedToast(res.ok, res.total, res.fail)
        : ('일괄 저장 · ' + res.ok + '/' + res.total + ' 시트를 전달 대기함에 넣었어요');
      if (res.fail.length) { toast(msg, { error: true, retry: saveAll }); } else if (res.total) { toast(msg); }
      if (blankNote) { toast(blankNote); }
      showReview(memos);
      return res;
    });
  }, function (err) {
    saveFailed = true;
    finishSaveAll();
    console.warn('[dws] save-all', err);
    toast(failureText('일괄 저장 실패', null), { error: true, retry: saveAll });
    return null;
  });
}

/** 저장 창(save-send.js) — 전달본과 달라진 다른 시트를 그려 전달 대기함에 넣는다. 상태 PUT 은 부른 쪽(save)이 이미 했다.
    끝나면 원래 시트로 돌아온다. 돌려주는 값 = {ok, fail, total}(설계서 docs/specs/2026-11-06-wizard-send-stale-sheets_SPEC.md). */
export function queueSheets(ids) {
  if (!canSave || saveInFlight || !ids || !ids.length) { return Promise.resolve({ ok: 0, fail: [], total: 0 }); }
  saveInFlight = true;
  els.saveBtn.disabled = true;
  if (els.saveAllBtn) { els.saveAllBtn.disabled = true; }
  const origIdx = wiz.current;
  const SS = window.FomsSaveStatus;
  return eachSheetToBlob(function (blob, s) {
    const sig = SS ? SS.sheetSig(s) : '';
    return postSheetPngBlob(blob, s, sig).then(function () { noteQueued(s, sig); });
  }, '바뀐 시트 넣는 중', ids).then(function (res) {
    switchSheet(origIdx);
    finishSaveAll();
    refreshPending();
    return res;
  }, function (err) {
    console.warn('[dws] queue-sheets', err);
    switchSheet(origIdx);
    finishSaveAll();
    return { ok: 0, fail: ids.slice(), total: ids.length };
  });
}

function finishSaveAll() {
  saveInFlight = false;
  els.saveBtn.disabled = false;
  if (els.saveAllBtn) { els.saveAllBtn.disabled = false; }
  renderSaveStatus();
}

/** 나가기 — 도면 작업실 상세로 복귀. 미저장(dirty)이면 확인 후 이동한다(기존 dirty
 *  가드 재사용). 의도적 이탈이므로 leaving 플래그로 beforeunload 중복 프롬프트를 막는다.
 *  order id 가 없으면 history.back → 작업실 대시보드 순으로 폴백한다. */
/** [저장]·[일괄 저장] 단추 → 같이 할 일 고르기 창(save-send.js, 설계서 2026-11-05-wizard-save-send-options). 창을 열었으면 true. */
function openSaveSend(kind) { return !!(window.FomsSaveSend && window.FomsSaveSend.open(kind)); }
