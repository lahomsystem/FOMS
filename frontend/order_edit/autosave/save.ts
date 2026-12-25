/** 쓰던 주문서를 저절로 저장한다. */
import { offer } from '../../shell/hub';
import {
  collectPayload,
  draftToken,
  editCompareJson,
  hasItemPricing,
  hasMeaningfulContent,
  takeSavedCells,
} from './collect';
import {
  MAX_WAITING_SNAPS,
  clearEditLocal,
  clearLocal,
  isAddDraftMode,
  isEditMode,
  isMine,
  purgeLegacyLocalStorage,
  readJson,
  readLocal,
  removeKey,
  resolvedEditOrderId,
  saveEditLocal,
  saveLocal,
  waitingStorageKey,
  workStorageKey,
  writeWaiting,
} from './kept';
import {
  applyLocalSnapshot,
  bindInputs,
  maybeOfferEditRestore,
  offerAddDraft,
  offerNext,
  relTime,
  showIndicator,
} from './restore';

const LOCAL_DEBOUNCE_MS = 700;
const SERVER_DEBOUNCE_MS = 2500;
const AUTOSAVE_URL = "/api/orders/erp/draft/autosave";
export const GET_DRAFT_URL = "/api/orders/erp/draft";
const DISCARD_URL = "/api/orders/erp/draft/discard";

export let _localTimer = null;
export let _serverTimer = null;
let _lastServerJson = null;
let _started = false;
/** edit 모드: 서버에서 폼을 채운 직후 baseline. 변경 없으면 작업본 저장/복원 배너 금지. */
export let _editBaselineJson = null;
// 저장이 서버에 가지 못했다. 다시 이어지거나 화면을 다시 볼 때 그때의 양식으로 한 번 더 저장한다.
let _unsent = false;
// 명시 저장 뒤에는 자동저장을 멈춘다. 떠나는 화면이 방금 저장한 내용을 기기에 다시 써서
// 다음에 열 때 미저장으로 보이는 일을 막는다. 사용자가 다시 입력(schedule)하면 풀린다.
export let _suspended = false;
// 이어쓸 초안을 불러오는 중("server" · 브라우저의 새 글까지 얹을 때는 "newer"). 양식에는 아직 다른 손님 글이 있어,
// 이때 적으면 불러올 초안이 그 글로 덮인다.
export let _loading = "";
/** 안내만 띄우고 아직 답([이어쓰기] · [버리기])을 못 받은 작업본(새것부터). 지금 고치는 내용과 자리를 따로 쓴다. */
export let _waiting = [];
/** 서버 초안에 적는 중인 요청이 모두 끝나면 끝나는 약속. */
let _serverSaving = Promise.resolve();
/** 저장을 시작할 때의 버전 번호(settleEditSnaps). */
let _versionBeforeSave = null;
/** 저장을 시작할 때의 폼 내용과, 그 뒤 저장이 끝나기 전에 사람이 더 썼는가. */
let _savingJson = null;
let _typedWhileSaving = false;

/**
 * 답을 기다리는 작업본을 하나씩 change 에 넘기고, 돌려받은 것만 남긴다. 브라우저에 적힌 목록은 다시 읽어 고친다 —
 * 그사이 다른 창이 저장하며 지운 작업본을 되살리지 않게.
 */
function updateWaiting(change) {
  _waiting = _waiting.map(change).filter(Boolean);
  writeWaiting((readJson(waitingStorageKey()) || []).map(change).filter(Boolean));
}

/** edit: 서버 로드 직후 폼 상태(collectPayload)를 baseline으로 고정. */
export function captureEditBaseline() {
  _editBaselineJson = isEditMode() ? JSON.stringify(collectPayload()) : null;
}

/** edit: baseline 대비 실제 필드 변경이 있는지. */
export function isEditPayloadDirty(payload) {
  if (!isEditMode() || !_editBaselineJson) return false;
  try {
    return editCompareJson(payload) !== editCompareJson(JSON.parse(_editBaselineJson));
  } catch (e) {
    return false;
  }
}

/** edit: 사람이 고치고 저장하지 않은 것이 있나. 모르면 있다고 본다 — 폼을 새로 그려도 되는지 정할 때 쓴다. */
function hasUnsavedEdits() {
  return !_editBaselineJson || isEditPayloadDirty(collectPayload());
}

// ── 서버 draft 계층 ────────────────────────────────────────────────
function serverPayloadJson(payload) {
  return JSON.stringify(payload);
}

/**
 * 서버에 보낼 글. 쓰고 있는 초안 번호를 함께 싣는다 — 번호가 없으면 서버는 지난번에 쓰던 초안을 덮지 않고 새 초안을 만든다.
 */
function serverBody(payload, extra) {
  return JSON.stringify(Object.assign({}, payload, { order_id: window.ORDER_ID || 0 }, extra));
}

/** 새 주문의 지금 양식을 서버 초안에 적는다. 다 적으면 끝나는 약속을 돌려준다. */
export function saveServer() {
  if (_suspended || _loading || !isAddDraftMode()) return Promise.resolve();
  const payload = collectPayload();
  if (!hasMeaningfulContent(payload) && !(window.ORDER_ID > 0)) return Promise.resolve();
  const json = serverPayloadJson(payload);
  if (json === _lastServerJson) return _serverSaving; // 변경 없음 → 네트워크/DB 절약
  _lastServerJson = json;
  const askedId = window.ORDER_ID || 0;
  const sent = fetch(AUTOSAVE_URL, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: serverBody(payload),
  })
    .then(function (res) {
      return res.json();
    })
    .then(function (data) {
      _unsent = !(data && data.success);
      if (!_unsent) {
        // 처음 만든 초안이거나, 이어쓰던 초안이 그사이 치워져 새로 만든 초안이다.
        if (data.order_id && data.order_id !== askedId && (window.ORDER_ID || 0) === askedId) {
          window.erpSetOrderId(data.order_id);
          if (askedId) window.__erpLastMutationVersion = null;
        }
        // 자동저장이 만든 초안의 낙관 잠금 번호(첫 명시 저장의 If-Match). 이미 번호가 있으면 덮지 않는다.
        if (typeof data.mutation_version === "number" && typeof window.__erpLastMutationVersion !== "number") {
          window.__erpLastMutationVersion = data.mutation_version;
        }
        showIndicator("✓ 자동저장됨");
      } else {
        _lastServerJson = null; // 실패 → 다음 변화 때 재시도
      }
    })
    .catch(function () {
      _lastServerJson = null;
      _unsent = true;
    });
  _serverSaving = Promise.all([_serverSaving, sent]);
  return _serverSaving;
}

/** 못 보낸 저장이 있으면 지금 양식으로 다시 저장한다. */
export function resendUnsent() {
  if (!_unsent) return;
  clearTimeout(_serverTimer);
  saveServer();
}

export function beaconFlush() {
  if (_suspended || _loading) return;
  if (!isAddDraftMode()) return;
  const payload = collectPayload();
  if (!hasMeaningfulContent(payload) && !(window.ORDER_ID > 0)) return;
  try {
    if (navigator.sendBeacon) {
      // sendBeacon 은 머리글을 못 실어 CSRF 토큰을 본문에 넣는다(서버가 본문의 csrf_token 도 받는다).
      const beaconBody = serverBody(payload, { csrf_token: window.fomsCsrfToken ? window.fomsCsrfToken() : "" });
      navigator.sendBeacon(AUTOSAVE_URL, new Blob([beaconBody], { type: "application/json" }));
      return;
    }
  } catch (e) {}
  try {
    fetch(AUTOSAVE_URL, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: serverBody(payload),
      keepalive: true,
    });
  } catch (e) {}
}

// ── 입력 → 디바운스 스케줄 ─────────────────────────────────────────
export function schedule() {
  // 실제 사용자 입력은 저장 후 중단(_suspended)을 해제한다(편집 재개).
  _suspended = false;
  _typedWhileSaving = true;
  if (isAddDraftMode()) {
    clearTimeout(_localTimer);
    _localTimer = setTimeout(saveLocal, LOCAL_DEBOUNCE_MS);
    clearTimeout(_serverTimer);
    _serverTimer = setTimeout(saveServer, SERVER_DEBOUNCE_MS);
  } else if (isEditMode()) {
    // 편집은 localStorage 작업본만(라이브 주문 오염 방지). 서버 반영은 '저장'.
    clearTimeout(_localTimer);
    _localTimer = setTimeout(saveEditLocal, LOCAL_DEBOUNCE_MS);
  }
}

export function showRestoreBanner(source, info) {
  const banner = document.getElementById("erp-restore-banner");
  if (!banner) return;
  const timeEl = document.getElementById("erp-restore-time");
  if (timeEl && info && info.timeText) timeEl.textContent = info.timeText;
  banner.style.display = "";

  const resumeBtn = document.getElementById("erp-restore-resume");
  const discardBtn = document.getElementById("erp-restore-discard");

  function hide() {
    banner.style.display = "none";
  }

  if (resumeBtn) {
    resumeBtn.onclick = function () {
      hide();
      setTypedAside().then(function (setAside) {
        const done = setAside
          ? "먼저 쓰던 내용을 불러왔습니다. 방금 쓴 내용은 다음에 열 때 다시 묻습니다."
          : "작성 내용을 불러왔습니다";
        const ms = setAside ? 6000 : undefined;
        const fromServer = function (draft) {
          resumeServerDraft(draft, setAside || pageDraft()).then(function (loaded) {
            if (!loaded) banner.style.display = "";
            showIndicator(loaded ? done : "먼저 쓰던 내용을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.", loaded ? ms : 6000);
          });
        };
        if (source === "server") {
          fromServer(info);
          return;
        }
        if (source === "local") {
          // 서버에 이 글의 초안이 있으면 거기에 이어 적는다. 새로 만들면 같은 손님 초안이 둘이 된다.
          findOpenDraft(info.snap).then(function (id) {
            if (id) {
              fromServer({ order_id: id, newer: info.snap });
              return;
            }
            applyLocalSnapshot(info.snap);
            dropWaiting(info.snap);
            _suspended = false;
            saveLocal();
            showIndicator(done, ms);
          });
          return;
        }
        applyLocalSnapshot(info.snap);
        // 이제 이 화면이 고치는 내용이다 — 기다리는 자리에서 빼고 고치는 자리에 적는다.
        dropWaiting(info.snap);
        _suspended = false;
        // 고칠 때 본 버전 번호로 저장해야, 그사이 다른 직원이 고쳤을 때 서버가 알아채고 덮어쓸지 묻는다.
        // 번호를 모르는 옛 작업본은 비워 둔다 — 그러면 저장할 때 늘 묻는다.
        const base = info.snap.base_version;
        window.__erpLastMutationVersion = typeof base === "number" ? base : null;
        saveEditLocal();
        showIndicator(done, ms);
      });
    };
  }
  if (discardBtn) {
    discardBtn.onclick = function () {
      if (!confirm("저장하지 않은 수정 내용을 버리시겠습니까?")) return;
      // 안내한 것만 버린다. 저장된 주문과 지금 쓰는 내용은 건드리지 않는다.
      hide();
      if (source !== "server") {
        dropWaiting(info.snap);
        offerNext(offerWaiting());
        return;
      }
      if (info.newer) dropWaiting(info.newer);
      fetch(DISCARD_URL, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft_token: draftToken(), order_id: info.order_id }),
      })
        .then(offerAddDraft)
        .then(offerNext)
        .catch(function () {});
    };
  }
}

/**
 * [이어쓰기] 앞에, 안내를 둔 채 이 화면에 새로 쓴 글을 따로 둔다. 다음에 열 때 다시 묻는다.
 * 새 주문은 서버 초안에 마저 적어 두고, 저장된 주문은 브라우저의 기다리는 자리로 옮긴다. 그 뒤로 이 화면이 적는 것이
 * 따로 둔 글을 덮지 않게 표식도 새로 짓는다. 따로 둔 글이 있으면 그 글의 초안(pageDraft)으로 끝나는 약속을 돌려준다.
 */
function setTypedAside() {
  const payload = collectPayload();
  const typed = isEditMode() ? isEditPayloadDirty(payload) : hasMeaningfulContent(payload);
  if (!typed) return Promise.resolve(false);
  clearTimeout(_localTimer);
  clearTimeout(_serverTimer);
  if (isEditMode()) saveEditLocal();
  else saveLocal();
  const snap = readJson(workStorageKey());
  return saveServer().then(function () {
    // 새 주문이 서버에 갔으면 서버 초안이 기다린다. 못 갔으면 브라우저에 적은 것을 기다리게 둔다.
    if (isMine(snap) && (isEditMode() || _unsent)) addWaiting(snap);
    const draft = pageDraft();
    removeKey(workStorageKey());
    window.__ERP_DRAFT_REQUEST_TOKEN = "";
    _lastServerJson = null;
    _unsent = false;
    if (isAddDraftMode()) {
      if (typeof window.erpSetOrderId === "function") window.erpSetOrderId(0);
      window.ORDER_ID = 0;
      window.__erpLastMutationVersion = null;
    }
    return draft;
  });
}

/** 이 화면이 지금 쓰는 초안의 번호 · 표식 · 버전. */
function pageDraft() {
  return { id: window.ORDER_ID || 0, token: draftToken(), version: window.__erpLastMutationVersion };
}

/** 이 작업본의 서버 초안이 아직 열려 있으면 그 번호로, 아니면 0 으로 끝나는 약속. 이미 저장된 주문이면 옛 글로 덮으면 안 된다. */
function findOpenDraft(snap) {
  if (!snap.order_id) return Promise.resolve(0);
  _loading = "server";
  return fetch("/api/orders/" + snap.order_id + "/structured", { credentials: "same-origin" })
    .then(function (res) { return res.json(); })
    .then(function (data) { return (data.structured_data.meta || {}).draft ? snap.order_id : 0; })
    .catch(function () { return 0; })
    .then(function (id) {
      _loading = "";
      return id;
    });
}

/**
 * 서버 초안을 불러와 이어 쓴다. 불러왔으면 true 로 끝나는 약속을 돌려준다. 못 불러오면 화면에 남은 글이 그 초안을
 * 덮지 않게, 쓰던 초안(before)으로 되돌린다.
 */
function resumeServerDraft(info, before) {
  _loading = info.newer ? "newer" : "server";
  window.erpSetOrderId(info.order_id);
  return window.erpLoadStructured().catch(function () {}).then(function () {
    _loading = "";
    if (!window.__erpStructuredLoadSucceeded) {
      window.erpSetOrderId(before.id);
      window.__ERP_DRAFT_REQUEST_TOKEN = before.token;
      window.__erpLastMutationVersion = before.version;
      return false;
    }
    if (info.newer) {
      applyLocalSnapshot(info.newer);
      dropWaiting(info.newer);
      _suspended = false;
      saveLocal();
      saveServer();
    }
    return true;
  });
}

/**
 * 브라우저에 적힌 작업본 가운데 안내할 것(keep)을 모아 기다리는 자리로 옮긴다 — 쓰는 자리에 그대로 두면 이 화면이
 * 새로 쓴 것을 적거나 지울 때 함께 사라진다. 이 화면이 이미 적은 것은 지금 쓰는 글이라 그 자리에 둔다.
 */
export function collectWaiting(keep) {
  const working = readJson(workStorageKey());
  const writers = [];
  _waiting = [isMine(working) ? null : working]
    .concat(readJson(waitingStorageKey()) || [])
    .filter(function (snap) {
      if (!snap || !snap.payload || writers.indexOf(snap.payload.draft_token) >= 0) return false;
      writers.push(snap.payload.draft_token); // 다른 창이 아직 쓰고 있으면 옮긴 뒤에 또 적는다 — 새것 하나만 남긴다
      return keep(snap);
    })
    .slice(0, MAX_WAITING_SNAPS);
  if (writeWaiting(_waiting) && !isMine(working)) removeKey(workStorageKey());
}

/** 기다리는 작업본 가운데 가장 새것을 안내한다. 안내했으면 true. */
export function offerWaiting() {
  if (!_waiting.length) return false;
  showRestoreBanner(isEditMode() ? "local-edit" : "local", { snap: _waiting[0], timeText: relTime(_waiting[0].ts) });
  return true;
}

/** 작업본 하나를 기다리는 자리 맨 앞에 둔다. */
function addWaiting(snap) {
  _waiting = [snap].concat(_waiting).slice(0, MAX_WAITING_SNAPS);
  writeWaiting([snap].concat(readJson(waitingStorageKey()) || []).slice(0, MAX_WAITING_SNAPS));
}

/** 작업본 하나를 치운다. 저장 공간이 차서 자리를 못 옮겼으면 쓰는 자리에 그대로 있으니 거기서도 지운다. */
function dropWaiting(snap) {
  // [이어쓰기]는 두 작업본을 같은 순간에 적을 수 있어, 적은 시각만으로는 가려지지 않는다.
  function isSnap(other) {
    return !!other && other.ts === snap.ts && other.payload.draft_token === snap.payload.draft_token;
  }
  updateWaiting(function (other) { return isSnap(other) ? null : other; });
  if (isSnap(readJson(workStorageKey()))) removeKey(workStorageKey());
}

/**
 * edit: 저장이 끝나면 작업본을 정리한다. 이 화면이 적은 것은 저장했으니 지운다 — 같은 주문을 연 다른 창이 안내하며
 * 기다리는 자리로 옮겨 둔 것까지. 답을 안 한 안내의 작업본은 남기고, 방금 저장한 것을 그 글에 옮겨 적는다 — 안
 * 옮기면 이어쓴 뒤 저장할 때 방금 저장한 것이 옛 값으로 되돌아간다. 번호도 옮긴다. 안 옮기면 고친 다른 사람이
 * 없는데 '다른 사용자가 먼저 수정했습니다'라고 묻는다. 같은 칸을 둘 다 고쳤을 때는 그대로 두어 묻게 한다.
 */
function settleEditSnaps() {
  clearEditLocal();
  const before = JSON.parse(_editBaselineJson || "null");
  const saved = JSON.parse(_savingJson || "null");
  updateWaiting(function (snap) {
    if (isMine(snap)) return null;
    const clashes = [];
    if (before && saved) snap.payload = takeSavedCells(snap.payload, before, saved, clashes);
    if (!clashes.length && snap.base_version === _versionBeforeSave) snap.base_version = window.__erpLastMutationVersion;
    return snap;
  });
}

function start() {
  if (_started) return;
  if (isAddDraftMode()) {
    _started = true;
    purgeLegacyLocalStorage();
    bindInputs();
    offerAddDraft();
    return;
  }
  // edit 모드(저장된 주문 편집): 주문 데이터가 비동기로 로드된 뒤에 바인딩·복원 제시.
  // 로드 전에 바인딩하면 erpLoadStructured의 폼 채움이 자동저장으로 잡힐 수 있다.
  if (
    window.ERP_ORDER_ENABLED &&
    typeof window.isErpOrderDraftMode === "function" &&
    !window.isErpOrderDraftMode()
  ) {
    _started = true;
    let tries = 0;
    (function waitLoaded() {
      if (!isEditMode()) {
        // 아직 ORDER_ID 미확정. 잠깐 대기(탭/마운트 지연).
        if (tries++ > 60) return;
        setTimeout(waitLoaded, 150);
        return;
      }
      if (window.__erpStructuredLoadSucceeded || tries++ > 40) {
        captureEditBaseline();
        bindInputs();
        maybeOfferEditRestore();
        return;
      }
      setTimeout(waitLoaded, 150);
    })();
  }
}

/** 탭 복귀 시 서버 재조회로 DOM을 덮어써도 되는지 판단하기 위한 dirty 신호.
 *  미저장 편집이 있으면 true → 호출측이 재조회를 스킵해 입력을 보존한다.
 *  데이터 보존 우선: 불확실하면 dirty로 본다(false negative=유실이 최악).
 *  단가 묶음이 붙은 주문은 열어 보기만 해도 true 다. 그래야 탭을 오갈 때 폼을 다시 그리지 않아 펼쳐 둔
 *  제품과 쓰던 할인 줄이 남고, PUSH 가 먼저 저장해서 다른 직원이 고쳤는지 서버가 본다. */
function isDirty() {
  try {
    const payload = collectPayload();
    if (isEditMode()) {
      return isEditPayloadDirty(payload) || (!!_editBaselineJson && hasItemPricing(payload));
    }
    if (isAddDraftMode()) {
      // 서버로 아직 flush 안 된 변경이 있으면 dirty(null 비교도 dirty로 안전측).
      return serverPayloadJson(payload) !== _lastServerJson;
    }
  } catch (e) {}
  return false;
}

/** 탭 복귀 clean 경로에서 erpLoadStructured로 폼이 서버 최신으로 갱신된 뒤,
 *  edit baseline을 새 상태로 재고정한다(이후 dirty 오판 방지). */
function recaptureBaseline() {
  try { captureEditBaseline(); } catch (e) {}
}

/**
 * PUSH 나 AS 도면 확인이 주문 번호를 from 에서 to 로 올렸다. 이 폼에 없는 기록만 적으니, 그 앞 번호를 보고 쓴 작업본은 새 번호를 본
 * 것과 같다 — 안 옮기면 이어쓴 뒤 저장할 때 고친 사람이 없는데 덮어쓸지 묻는다.
 */
function followRecordVersion(from, to) {
  if (!isEditMode()) return;
  function move(snap) {
    if (snap.base_version === from) snap.base_version = to;
    return snap;
  }
  const working = readJson(workStorageKey());
  if (working && working.base_version === from) {
    try { localStorage.setItem(workStorageKey(), JSON.stringify(move(working))); } catch (e) {}
  }
  updateWaiting(move);
}

export function startOrderAutosave(): void {
  if (window.__ERP_AUTOSAVE_BOUND) return;

  // 양식이 서버 내용으로 다 채워졌다 — 첨부 목록을 기다리는 동안 쓴 글은 적어도 된다. 얹을 새 글이 남았으면 아직이다.
  document.addEventListener("foms:erp-structured-loaded", function () { if (_loading === "server") _loading = ""; });

  // 명시 저장이 시작되면 바로 멈춘다. 끝나길 기다리면 그 사이의 자동저장이 주문을 초안으로 되돌린다.
  document.addEventListener("erp:order-saving", function () {
    saveEditLocal(); // 저장이 안 되면(덮어쓰기 취소 · 연결 끊김) 방금 쓴 것까지 작업본으로 남는다. 저장되면 지운다
    _suspended = true;
    var payload = collectPayload();
    _savingJson = JSON.stringify(payload);
    _typedWhileSaving = false;
    _versionBeforeSave = window.__erpLastMutationVersion;
    clearTimeout(_localTimer);
    clearTimeout(_serverTimer);
  });

  // 명시 저장 성공 시 자동저장 흔적 정리(add draft + edit 작업본) → 재진입 복원 배너 미표시.
  document.addEventListener("erp:order-saved", function () {
    _suspended = true;
    // 새 주문의 작업본은 그 주문을 저장했을 때만 지운다 — 다른 주문을 저장했다고 쓰던 새 주문이 사라지면 안 된다.
    var draft = readLocal();
    if ((isAddDraftMode() && isMine(draft)) || (draft || {}).order_id === resolvedEditOrderId()) clearLocal();
    settleEditSnaps();
    _lastServerJson = null;
    _unsent = false;
    _editBaselineJson = null;
    clearTimeout(_localTimer);
    clearTimeout(_serverTimer);
    // 저장 후 폼 상태가 baseline — 재입력 전 이탈 시 복원 배너 오인 방지.
    captureEditBaseline();
    if (_typedWhileSaving && isEditMode()) {
      // 저장이 오가는 동안 쓴 글은 이번 저장에 실리지 않았다 — 저장한 내용을 기준으로 두고 작업본에 적는다.
      _editBaselineJson = _savingJson;
      _suspended = false;
      saveEditLocal();
    }
  });

  window.__ERP_AUTOSAVE_BOUND = true;
  offer('fomsErpAutosave', { clearLocal: clearLocal, saveServer: saveServer, start: start, isDirty: isDirty, hasUnsavedEdits: hasUnsavedEdits, recaptureBaseline: recaptureBaseline, followRecordVersion: followRecordVersion }, { forOldScripts: true });

  // erp-order-shared.js가 surface를 준비한 뒤 시작. ERP 탭이 늦게 활성화되는
  // 경우(?open=erp-order 아님)도 탭 최초 표시에서 start.
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
  document.getElementById("erp-order-tab")?.addEventListener("shown.bs.tab", start);
}
