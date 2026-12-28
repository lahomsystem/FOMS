/** 저절로 저장하기를 시작하고, [저장]을 누를 때 멈추고 정리한다. */
import { offer } from '../../shell/hub';
import { type LoadedPage } from '../shared/load';
import { isErpOrderDraftMode } from '../shared/order-id';
import {
  captureEditBaseline,
  editBaselineJson,
  hasUnsavedEdits,
  recaptureBaseline,
  setEditBaseline,
} from './baseline';
import { type FormPayload, collectPayload, takeSavedCells } from './collect';
import { loading, setLoading, setSuspended } from './hold';
import {
  clearEditLocal,
  clearLocal,
  isAddDraftMode,
  isEditMode,
  isMine,
  purgeLegacyLocalStorage,
  readLocal,
  resolvedEditOrderId,
  saveEditLocal,
} from './kept';
import { bindInputs, maybeOfferEditRestore, offerAddDraft } from './restore';
import { forgetSent, isDirty, markSaving, saveServer, stopTimers, typedWhileSaving } from './save';
import { followRecordVersion, updateWaiting } from './waiting';

let started = false;
/** 저장을 시작할 때의 버전 번호와 폼 내용(settleEditSnaps). */
let versionBeforeSave: number | null | undefined = null;
let savingJson: string | null = null;

/**
 * 저장이 끝나면 저장된 주문의 작업본을 정리한다. 이 화면이 적은 것은 저장했으니 지운다 — 같은 주문을 연 다른 창이 안내하며
 * 기다리는 자리로 옮겨 둔 것까지. 답을 안 한 안내의 작업본은 남기고, 방금 저장한 것을 그 글에 옮겨 적는다 — 안
 * 옮기면 이어쓴 뒤 저장할 때 방금 저장한 것이 옛 값으로 되돌아간다. 번호도 옮긴다. 안 옮기면 고친 다른 사람이
 * 없는데 '다른 사용자가 먼저 수정했습니다'라고 묻는다. 같은 칸을 둘 다 고쳤을 때는 그대로 두어 묻게 한다.
 */
function settleEditSnaps(): void {
  clearEditLocal();
  const before = JSON.parse(editBaselineJson || 'null');
  const saved = JSON.parse(savingJson || 'null');
  updateWaiting((snap) => {
    if (isMine(snap)) return null;
    const clashes: unknown[] = [];
    if (before && saved) snap.payload = takeSavedCells(snap.payload, before, saved, clashes) as FormPayload;
    if (!clashes.length && snap.base_version === versionBeforeSave) snap.base_version = window.__erpLastMutationVersion;
    return snap;
  });
}

/** 양식이 있는 화면이면 고치는 것을 지켜보기 시작한다. 여러 번 불러도 한 번만 한다. */
function start(): void {
  if (started) return;
  if (isAddDraftMode()) {
    started = true;
    purgeLegacyLocalStorage();
    bindInputs();
    offerAddDraft();
    return;
  }
  if (window.ERP_ORDER_ENABLED && !isErpOrderDraftMode()) {
    started = true;
    waitLoaded(0);
  }
}

/** 저장된 주문은 서버의 내용이 다 채워진 뒤에 지켜본다. 먼저 하면 채우는 것을 사람이 고친 것으로 안다. */
function waitLoaded(tries: number): void {
  const ready = isEditMode();
  // 주문 번호가 아직 없으면 탭이 늦게 그려지는 것이라 조금 더 기다린다.
  if (!ready && tries > 60) return;
  if (ready && ((window as LoadedPage).__erpStructuredLoadSucceeded || tries > 40)) {
    captureEditBaseline();
    bindInputs();
    maybeOfferEditRestore();
    return;
  }
  setTimeout(() => waitLoaded(tries + 1), 150);
}

/** [저장]을 누르면 바로 멈춘다. 끝나길 기다리면 그 사이의 자동저장이 주문을 초안으로 되돌린다. */
function pauseWhileSaving(): void {
  saveEditLocal(); // 저장이 안 되면(덮어쓰기 취소 · 연결 끊김) 방금 쓴 것까지 작업본으로 남는다. 저장되면 지운다
  setSuspended(true);
  savingJson = JSON.stringify(collectPayload());
  markSaving();
  versionBeforeSave = window.__erpLastMutationVersion;
  stopTimers();
}

/** 저장이 끝나면 적어 둔 작업본을 지운다. 그래야 다시 열 때 이어쓸지 묻지 않는다. */
function settleAfterSave(): void {
  setSuspended(true);
  // 새 주문의 작업본은 그 주문을 저장했을 때만 지운다 — 다른 주문을 저장했다고 쓰던 새 주문이 사라지면 안 된다.
  const draft = readLocal();
  if ((isAddDraftMode() && isMine(draft)) || draft?.order_id === resolvedEditOrderId()) clearLocal();
  settleEditSnaps();
  forgetSent();
  stopTimers();
  captureEditBaseline();
  if (typedWhileSaving && isEditMode()) {
    // 저장이 오가는 동안 쓴 글은 이번 저장에 실리지 않았다 — 저장한 내용을 기준으로 두고 작업본에 적는다.
    setEditBaseline(savingJson);
    setSuspended(false);
    saveEditLocal();
  }
}

export function startOrderAutosave(): void {
  if ((window as { __ERP_AUTOSAVE_BOUND?: boolean }).__ERP_AUTOSAVE_BOUND) return;

  // 양식이 서버 내용으로 다 채워졌다 — 첨부 목록을 기다리는 동안 쓴 글은 적어도 된다. 얹을 새 글이 남았으면 아직이다.
  document.addEventListener('foms:erp-structured-loaded', () => { // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
    if (loading === 'server') setLoading('');
  });
  document.addEventListener('erp:order-saving', pauseWhileSaving); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
  document.addEventListener('erp:order-saved', settleAfterSave); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다

  (window as { __ERP_AUTOSAVE_BOUND?: boolean }).__ERP_AUTOSAVE_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시
  offer('fomsErpAutosave', {
    clearLocal, saveServer, start, isDirty, hasUnsavedEdits, recaptureBaseline, followRecordVersion,
  }, { forOldScripts: true });

  // 화면이 다 그려진 뒤 시작한다. 주문서 탭을 나중에 처음 열 때도 시작한다.
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  else start();
  document.getElementById('erp-order-tab')?.addEventListener('shown.bs.tab', start);
}
