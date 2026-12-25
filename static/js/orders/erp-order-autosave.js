/**
 * ERP Order 자동저장 — 새 주문(add_order)과 저장된 주문(edit_order)이 함께 쓴다.
 *
 * 2계층 안전망:
 *  - localStorage 즉시 미러(700ms debounce): 같은 기기 새로고침/탭이탈/크래시 복구. DB 비용 0.
 *  - 서버 draft 자동저장(2.5s debounce + blur + beforeunload beacon): 교차기기/스토리지 청소 생존.
 *    의미 있는 내용이 있을 때만 서버 draft를 생성/갱신한다(빈 draft row 폭증 방지).
 *
 * 명시 저장은 PUT /orders/<id>/structured 가 맡고, 자동저장 주소는 검증·단계 전환 없이 입력만 보존한다.
 *
 * 재실행 안전(idempotent): window.__ERP_AUTOSAVE_BOUND 싱글톤 가드.
 */
(function () {
  "use strict";

  if (window.__ERP_AUTOSAVE_BOUND) return;

  var LS_KEY_PREFIX = "foms:erp-add-autosave:v1";
  var LEGACY_LS_KEY = LS_KEY_PREFIX;
  var LOCAL_DEBOUNCE_MS = 700;
  var SERVER_DEBOUNCE_MS = 2500;
  var AUTOSAVE_URL = "/api/orders/erp/draft/autosave";
  var GET_DRAFT_URL = "/api/orders/erp/draft";
  var DISCARD_URL = "/api/orders/erp/draft/discard";

  // 편집 작업본의 형식 번호. 번호가 없으면 2026-12-24 전 화면이 남긴 작업본이다(isOldFalseEditSnap).
  var EDIT_SNAP_FORMAT = 2;
  // 답을 기다리는 작업본은 새것부터 이만큼만 둔다.
  var MAX_WAITING_SNAPS = 3;

  var _localTimer = null;
  var _serverTimer = null;
  var _lastServerJson = null;
  var _started = false;
  /** edit 모드: 서버에서 폼을 채운 직후 baseline. 변경 없으면 작업본 저장/복원 배너 금지. */
  var _editBaselineJson = null;
  // 저장이 서버에 가지 못했다. 다시 이어지거나 화면을 다시 볼 때 그때의 양식으로 한 번 더 저장한다.
  var _unsent = false;
  // 명시 저장 뒤에는 자동저장을 멈춘다. 떠나는 화면이 방금 저장한 내용을 기기에 다시 써서
  // 다음에 열 때 미저장으로 보이는 일을 막는다. 사용자가 다시 입력(schedule)하면 풀린다.
  var _suspended = false;
  // 이어쓸 초안을 불러오는 중("server" · 브라우저의 새 글까지 얹을 때는 "newer"). 양식에는 아직 다른 손님 글이 있어,
  // 이때 적으면 불러올 초안이 그 글로 덮인다.
  var _loading = "";
  /** 안내만 띄우고 아직 답([이어쓰기] · [버리기])을 못 받은 작업본(새것부터). 지금 고치는 내용과 자리를 따로 쓴다. */
  var _waiting = [];
  /** 서버 초안에 적는 중인 요청이 모두 끝나면 끝나는 약속. */
  var _serverSaving = Promise.resolve();
  /** 저장을 시작할 때의 버전 번호(settleEditSnaps). */
  var _versionBeforeSave = null;
  /** 저장을 시작할 때의 폼 내용과, 그 뒤 저장이 끝나기 전에 사람이 더 썼는가. */
  var _savingJson = null;
  var _typedWhileSaving = false;

  /** 공유 PC에서 logout 후 타 사용자 PII 노출 방지: user id별 localStorage 키. */
  function resolveCurrentUserId() {
    var cfg = document.getElementById("erp-order-config");
    if (!cfg) return "";
    var raw = (cfg.getAttribute("data-current-user-id") || "").trim();
    return raw && /^\d+$/.test(raw) ? raw : "";
  }

  function localStorageKey() {
    var uid = resolveCurrentUserId();
    return uid ? LS_KEY_PREFIX + ":u" + uid : LS_KEY_PREFIX + ":anon";
  }

  function purgeLegacyLocalStorage() {
    try {
      localStorage.removeItem(LEGACY_LS_KEY);
    } catch (e) {}
  }

  function isAddDraftMode() {
    // add_order ERP 탭(신규 draft)에서만 true.
    return (
      typeof window.isErpOrderDraftMode === "function" &&
      window.isErpOrderDraftMode() &&
      window.ERP_ORDER_ENABLED
    );
  }

  // ── edit 모드(저장된 주문 편집) ────────────────────────────────────
  // 저장된 주문을 불러와 편집할 때도 작업분을 잃지 않게 한다. 단 라이브 주문에
  // 키 입력마다 PUT하면 미완성 데이터가 대시보드에 반영되고 단계전환/이벤트가
  // 오발생하므로, 편집 자동저장은 localStorage 작업본(working copy)으로만 보존하고
  // 재진입 시 복원 배너로 되살린다. 실제 주문 반영은 '저장'(명시 PUT)이 담당한다.
  function resolvedEditOrderId() {
    var id = parseInt(String(window.ORDER_ID || "0"), 10) || 0;
    if (id > 0) return id;
    var card = document.querySelector(".card[data-erp-order-id]");
    if (card) {
      var v = parseInt(card.getAttribute("data-erp-order-id") || "0", 10) || 0;
      if (v > 0) return v;
    }
    return 0;
  }

  function isEditMode() {
    return (
      !!window.ERP_ORDER_ENABLED &&
      typeof window.isErpOrderDraftMode === "function" &&
      !window.isErpOrderDraftMode() &&
      resolvedEditOrderId() > 0
    );
  }

  function editLocalStorageKey() {
    var uid = resolveCurrentUserId();
    return LS_KEY_PREFIX + ":edit:" + (uid ? "u" + uid : "anon") + ":o" + resolvedEditOrderId();
  }

  /** 이 화면이 고치는 내용을 적는 자리. 새 주문은 사용자마다 하나, 저장된 주문은 주문마다 하나다. */
  function workStorageKey() {
    return isEditMode() ? editLocalStorageKey() : localStorageKey();
  }

  function waitingStorageKey() {
    return workStorageKey() + ":waiting";
  }

  function readJson(key) {
    try {
      return JSON.parse(localStorage.getItem(key) || "null");
    } catch (e) {
      return null;
    }
  }

  function removeKey(key) {
    try {
      localStorage.removeItem(key);
    } catch (e) {}
  }

  /**
   * 이 화면이 적은 작업본인가. 작업본에는 화면을 열 때마다 새로 짓는 표식(draft_token)이 함께 적힌다.
   * 아니면 남의 것(지난번 · 다른 창)이라, 답을 받기 전에는 지우지 않는다.
   */
  function isMine(snap) {
    return !!(snap && snap.payload) && snap.payload.draft_token === draftToken();
  }

  /** 이 화면이 적어 둔 편집 작업본을 지운다. */
  function clearEditLocal() {
    if (isMine(readJson(editLocalStorageKey()))) removeKey(editLocalStorageKey());
  }

  /** 답을 기다리는 작업본을 브라우저에 적는다. 적었으면 true. */
  function writeWaiting(snaps) {
    if (!snaps.length) {
      removeKey(waitingStorageKey());
      return true;
    }
    try {
      localStorage.setItem(waitingStorageKey(), JSON.stringify(snaps));
      return true;
    } catch (e) {
      return false;
    }
  }

  /**
   * 답을 기다리는 작업본을 하나씩 change 에 넘기고, 돌려받은 것만 남긴다. 브라우저에 적힌 목록은 다시 읽어 고친다 —
   * 그사이 다른 창이 저장하며 지운 작업본을 되살리지 않게.
   */
  function updateWaiting(change) {
    _waiting = _waiting.map(change).filter(Boolean);
    writeWaiting((readJson(waitingStorageKey()) || []).map(change).filter(Boolean));
  }

  /**
   * edit: 사람이 이 폼에서 고치고 [저장]해야 남는 것만 추린다. 폼을 읽을 때 딸려 오는 나머지까지 견주면 열어 보기만
   * 하거나 PUSH 만 보내도 '고친 것'이 된다. 빼는 것:
   *  - 화면 사본에서 그대로 옮겨 싣는 키(AS 기록 …). 그 가운데 사람이 고치는 시공 담당자와 견적서 손줄은 남긴다.
   *  - 단계 말고 workflow 에 딸린 기록
   *  - 입금 확인 · 잔금 결제수단: 누르는 순간 서버에 저장된다. 초안은 [저장]해야 남으니 그대로 둔다.
   *  - 품목마다 붙는 단가 묶음(pricing): 제품명 · 규격 · 옵션 · 금액 칸에서 계산한 값이라 고치면 그 칸에서 드러난다.
   *    읽을 때마다 시각(computed_at)이 새로 찍히고, 제품 목록이 늦게 오면 나중에 붙는다.
   */
  function editedParts(sd) {
    var parts = Object.assign({}, sd);
    window.ERP_PRESERVED_TOP_LEVEL_KEYS.forEach(function (key) { delete parts[key]; });
    parts.workers = (sd.shipment || {}).construction_workers;
    parts.workflow = (sd.workflow || {}).stage;
    // 손줄은 값만 정한 차례로 견준다 — 서버를 다녀오면 칸 차례가 바뀌고, 견적서 탭은 열기만 해도 빈 목록을 만든다.
    parts.estimate_rows = hasEstimatePreviewContent(sd) ? sd.estimate_preview.manual_rows.map(function (row) {
      return [row.after_index, row.product_name, row.spec, row.color, row.quantity, row.amount, row.affects_total === true];
    }) : undefined;
    if (!window.erpIsDraftBackedOrder()) {
      parts.payment = Object.assign({}, sd.payment);
      Object.keys(parts.payment).forEach(function (key) {
        if (/_confirmed|^balance_method/.test(key)) delete parts.payment[key];
      });
    }
    parts.items = (sd.items || []).map(function (item) { return Object.assign({}, item, { pricing: undefined }); });
    return parts;
  }

  /** edit: 폼이 바뀌었는지 비교할 때 쓰는 문자열. 화면을 열 때마다 새로 짓는 표식(draft_token)은 뺀다. */
  function editCompareJson(payload) {
    var sd = payload && payload.structured_data;
    return JSON.stringify(Object.assign({}, payload, { draft_token: undefined, structured_data: sd ? editedParts(sd) : sd }));
  }

  /** 단가 묶음이 붙은 품목이 있나 — 제품 이름이 계산기 제품 목록과 같은 라홈 주문. */
  function hasItemPricing(payload) {
    var items = ((payload && payload.structured_data) || {}).items;
    return Array.isArray(items) && items.some(function (item) { return !!(item && item.pricing); });
  }

  /** edit: 서버 로드 직후 폼 상태(collectPayload)를 baseline으로 고정. */
  function captureEditBaseline() {
    _editBaselineJson = isEditMode() ? JSON.stringify(collectPayload()) : null;
  }

  /** edit: baseline 대비 실제 필드 변경이 있는지. */
  function isEditPayloadDirty(payload) {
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

  function saveEditLocal() {
    if (_suspended) return;
    if (!isEditMode()) return;
    var payload = collectPayload();
    if (!isEditPayloadDirty(payload)) {
      clearEditLocal();
      return;
    }
    try {
      var snap = {
        format: EDIT_SNAP_FORMAT,
        ts: Date.now(),
        order_id: resolvedEditOrderId(),
        edit: true,
        // 어느 버전의 주문을 보고 고쳤는지. 이어쓰기를 누르면 이 번호로 저장한다(showRestoreBanner).
        base_version: window.__erpLastMutationVersion,
        // 그때 서버 단계. 작업본의 단계와 같으면 단계는 안 건드린 것이다(restoredStage).
        base_stage: ((window.__erpLastStructuredData || {}).workflow || {}).stage,
        payload: payload,
      };
      localStorage.setItem(editLocalStorageKey(), JSON.stringify(snap));
      showIndicator("✓ 자동저장됨");
    } catch (e) {
      /* quota/iOS purge: 편집 복구는 best-effort */
    }
  }

  function draftToken() {
    if (typeof window.erpGetDraftRequestToken === "function") {
      return window.erpGetDraftRequestToken();
    }
    return "";
  }

  function getVal(id) {
    var el = document.getElementById(id);
    return el ? el.value || "" : "";
  }
  function getCheck(id) {
    var el = document.getElementById(id);
    return el ? !!el.checked : false;
  }

  function constructionType() {
    if (typeof window.erpGetRegionalConstructionType === "function") {
      try {
        return window.erpGetRegionalConstructionType() || "";
      } catch (e) {
        return "";
      }
    }
    return getVal("erp-regional-construction-type");
  }

  /** 현재 폼 상태를 자동저장 payload로 직렬화. */
  function collectPayload() {
    var structured = null;
    if (typeof window.erpCollectStructured === "function") {
      try {
        structured = window.erpCollectStructured();
      } catch (e) {
        structured = null;
      }
    }
    return {
      draft_token: draftToken(),
      structured_data: structured,
      received_date: getVal("erp-received-date"),
      received_time: getVal("erp-received-time"),
      notes: getVal("erp-notes"),
      is_self_measurement: getCheck("erp-self-measurement"),
      is_regional: getCheck("erp-regional-order"),
      construction_type: constructionType(),
      // 협력사 지방주문 상차일 — 바뀌면 미저장(dirty)으로 잡히고 로컬 복원에도 실린다.
      shipping_scheduled_date: getVal("erp-partner-load-date"),
    };
  }

  function autosaveCoerceAmount(value) {
    if (typeof window.erpCoerceAmount === "function") return window.erpCoerceAmount(value);
    if (value == null) return 0;
    if (typeof value === "object") return autosaveCoerceAmount(value.amount || value.raw || value.value || 0);
    if (typeof value === "number") return Number.isFinite(value) && value > 0 ? Math.round(value) : 0;
    var digits = String(value || "").replace(/[^0-9]/g, "");
    return digits ? parseInt(digits, 10) : 0;
  }

  function autosaveTextValue(value) {
    if (value == null) return "";
    if (typeof value === "object") return autosaveTextValue(value.value || value.raw || value.text || "");
    return String(value || "").trim();
  }

  function hasPaymentContent(sd) {
    var payment = sd && sd.payment && typeof sd.payment === "object" ? sd.payment : {};
    var legacy = sd && sd.payments && typeof sd.payments === "object" ? sd.payments : {};
    var totals = sd && sd.totals && typeof sd.totals === "object" ? sd.totals : {};
    if (autosaveCoerceAmount(payment.deposit || legacy.deposit || totals.deposit_amount) > 0) return true;
    if (autosaveCoerceAmount(payment.discount || totals.discount_amount) > 0) return true;
    if (autosaveTextValue(payment.free_input || legacy.free_input)) return true;
    if (autosaveTextValue(payment.cash_receipt || legacy.cash_receipt)) return true;
    if (autosaveTextValue(payment.balance_note)) return true;
    return false;
  }

  function hasEstimatePreviewContent(sd) {
    var preview = sd && sd.estimate_preview && typeof sd.estimate_preview === "object" ? sd.estimate_preview : {};
    var rows = Array.isArray(preview.manual_rows) ? preview.manual_rows : [];
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i] || {};
      var keys = ["product_name", "spec", "color", "quantity", "amount"];
      for (var k = 0; k < keys.length; k++) {
        if (String(row[keys[k]] || "").trim()) return true;
      }
    }
    return false;
  }

  /** 사람이 의미 있게 입력했는지(서버 draft 생성 가치 판단). 서버와 동일 기준. */
  function hasMeaningfulContent(payload) {
    if ((payload.notes || "").trim()) return true;
    var sd = payload.structured_data;
    if (!sd || typeof sd !== "object") return false;
    if (hasPaymentContent(sd) || hasEstimatePreviewContent(sd)) return true;
    var cust = (sd.parties && sd.parties.customer) || {};
    var name = (cust.name || "").trim();
    var phone = (cust.phone || "").trim();
    if (name && name !== "ERP Order") return true;
    if (phone && phone !== "000-0000-0000") return true;
    var site = sd.site || {};
    var addr = (site.address_full || site.address_main || "").trim();
    if (addr && addr !== "-") return true;
    var items = sd.items || [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i] || {};
      // 사용자가 실제로 채우는 필드만 본다. color/handle/misc/option_detail/internal은
      // 기본값 "상담"이 들어 있어, 포함하면 빈 폼도 "내용 있음"으로 오판 → 빈 draft가
      // 기존 draft를 덮어써 데이터 유실(production bug). product_name/spec/price만 신호.
      var keys = ["product_name", "spec", "price"];
      for (var k = 0; k < keys.length; k++) {
        if (String(it[keys[k]] || "").trim()) return true;
      }
    }
    return false;
  }

  function showIndicator(text, ms) {
    var el = document.getElementById("erp-autosave-indicator");
    if (!el) return;
    el.textContent = text || "✓ 자동저장됨";
    el.classList.remove("d-none");
    clearTimeout(el.__hideTimer);
    el.__hideTimer = setTimeout(function () {
      el.classList.add("d-none");
    }, ms || 2200);
  }

  // ── localStorage 계층 ──────────────────────────────────────────────
  function saveLocal() {
    if (_suspended || _loading) return;
    try {
      var payload = collectPayload();
      if (!hasMeaningfulContent(payload)) {
        // 빈 폼이면 이 화면이 적은 것을 지운다(이미 비웠으면 복원 배너 안 뜨게). 답을 안 한 안내의 작업본은 남긴다.
        if (isMine(readLocal())) clearLocal();
        return;
      }
      var snap = {
        ts: Date.now(),
        order_id: window.ORDER_ID || 0,
        payload: payload,
      };
      localStorage.setItem(localStorageKey(), JSON.stringify(snap));
    } catch (e) {
      /* quota/iOS purge 등은 서버 계층이 커버 */
    }
  }

  function readLocal() {
    try {
      var raw = localStorage.getItem(localStorageKey());
      if (!raw) return null;
      var snap = JSON.parse(raw);
      return snap && snap.payload ? snap : null;
    } catch (e) {
      return null;
    }
  }

  function clearLocal() {
    try {
      localStorage.removeItem(localStorageKey());
    } catch (e) {}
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
  function saveServer() {
    if (_suspended || _loading || !isAddDraftMode()) return Promise.resolve();
    var payload = collectPayload();
    if (!hasMeaningfulContent(payload) && !(window.ORDER_ID > 0)) return Promise.resolve();
    var json = serverPayloadJson(payload);
    if (json === _lastServerJson) return _serverSaving; // 변경 없음 → 네트워크/DB 절약
    _lastServerJson = json;
    var askedId = window.ORDER_ID || 0;
    var sent = fetch(AUTOSAVE_URL, {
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
  function resendUnsent() {
    if (!_unsent) return;
    clearTimeout(_serverTimer);
    saveServer();
  }

  function beaconFlush() {
    if (_suspended || _loading) return;
    if (!isAddDraftMode()) return;
    var payload = collectPayload();
    if (!hasMeaningfulContent(payload) && !(window.ORDER_ID > 0)) return;
    try {
      if (navigator.sendBeacon) {
        // sendBeacon 은 머리글을 못 실어 CSRF 토큰을 본문에 넣는다(서버가 본문의 csrf_token 도 받는다).
        var beaconBody = serverBody(payload, { csrf_token: window.fomsCsrfToken ? window.fomsCsrfToken() : "" });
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
  function schedule() {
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

  function bindInputs() {
    var pane = document.getElementById("erp-order");
    if (!pane) return;
    // 이벤트 위임: 동적 추가되는 품목 행까지 포함.
    pane.addEventListener("input", schedule, true);
    pane.addEventListener("change", schedule, true);
    pane.addEventListener(
      "click",
      function (event) {
        var target = event.target && event.target.closest && event.target.closest(".erp-payment-confirm-btn");
        if (!target) return;
        setTimeout(schedule, 0);
      },
      true
    );
    // 필드 이탈 시 즉시 flush.
    pane.addEventListener(
      "blur",
      function () {
        if (isAddDraftMode()) {
          clearTimeout(_serverTimer);
          saveServer();
        } else if (isEditMode()) {
          clearTimeout(_localTimer);
          saveEditLocal();
        }
      },
      true
    );
    window.addEventListener("beforeunload", function () {
      if (isAddDraftMode()) {
        beaconFlush();
      } else if (isEditMode()) {
        saveEditLocal();
      }
    });
    window.addEventListener("online", resendUnsent);
    // 모바일 백그라운드 전환(앱 전환/전화 수신) 시 flush — beforeunload 미발화 대비.
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState !== "hidden") {
        resendUnsent();
        return;
      }
      if (isAddDraftMode()) {
        saveLocal();
        beaconFlush();
      } else if (isEditMode()) {
        saveEditLocal();
      }
    });
  }

  // ── 복원 배너 ──────────────────────────────────────────────────────
  /** 간결한 상대 시간(모바일 가독성). 숫자 ts(ms) 또는 서버 문자열 모두 허용. */
  function relTime(value) {
    try {
      var d;
      if (typeof value === "number") {
        d = new Date(value);
      } else if (typeof value === "string" && value) {
        // 서버 "YYYY-MM-DD HH:MM:SS"는 로컬(KST 브라우저) 기준으로 파싱.
        d = new Date(value.replace(" ", "T"));
        if (isNaN(d.getTime())) d = new Date(value);
      } else {
        d = new Date();
      }
      if (isNaN(d.getTime())) return "";
      var diff = Math.max(0, Date.now() - d.getTime());
      var min = Math.floor(diff / 60000);
      if (min < 1) return "방금 전";
      if (min < 60) return min + "분 전";
      var hr = Math.floor(min / 60);
      if (hr < 24) return hr + "시간 전";
      if (hr < 48) return "어제";
      return d.getMonth() + 1 + "월 " + d.getDate() + "일";
    } catch (e) {
      return "";
    }
  }

  function showRestoreBanner(source, info) {
    var banner = document.getElementById("erp-restore-banner");
    if (!banner) return;
    var timeEl = document.getElementById("erp-restore-time");
    if (timeEl && info && info.timeText) timeEl.textContent = info.timeText;
    banner.style.display = "";

    var resumeBtn = document.getElementById("erp-restore-resume");
    var discardBtn = document.getElementById("erp-restore-discard");

    function hide() {
      banner.style.display = "none";
    }

    if (resumeBtn) {
      resumeBtn.onclick = function () {
        hide();
        setTypedAside().then(function (setAside) {
          var done = setAside
            ? "먼저 쓰던 내용을 불러왔습니다. 방금 쓴 내용은 다음에 열 때 다시 묻습니다."
            : "작성 내용을 불러왔습니다";
          var ms = setAside ? 6000 : undefined;
          var fromServer = function (draft) {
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
          var base = info.snap.base_version;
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

  /** 하나를 버린 뒤, 그보다 먼저 쓰던 것도 안내했으면(offered) 까닭을 알린다. */
  function offerNext(offered) {
    if (offered) showIndicator("버렸습니다. 그보다 먼저 쓰던 내용도 남아 있습니다.", 6000);
  }

  /**
   * [이어쓰기] 앞에, 안내를 둔 채 이 화면에 새로 쓴 글을 따로 둔다. 다음에 열 때 다시 묻는다.
   * 새 주문은 서버 초안에 마저 적어 두고, 저장된 주문은 브라우저의 기다리는 자리로 옮긴다. 그 뒤로 이 화면이 적는 것이
   * 따로 둔 글을 덮지 않게 표식도 새로 짓는다. 따로 둔 글이 있으면 그 글의 초안(pageDraft)으로 끝나는 약속을 돌려준다.
   */
  function setTypedAside() {
    var payload = collectPayload();
    var typed = isEditMode() ? isEditPayloadDirty(payload) : hasMeaningfulContent(payload);
    if (!typed) return Promise.resolve(false);
    clearTimeout(_localTimer);
    clearTimeout(_serverTimer);
    if (isEditMode()) saveEditLocal();
    else saveLocal();
    var snap = readJson(workStorageKey());
    return saveServer().then(function () {
      // 새 주문이 서버에 갔으면 서버 초안이 기다린다. 못 갔으면 브라우저에 적은 것을 기다리게 둔다.
      if (isMine(snap) && (isEditMode() || _unsent)) addWaiting(snap);
      var draft = pageDraft();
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
   * 작업본을 폼에 되살린다. 서버에서 불러올 때와 같은 함수(erpFillOrderForm)로 채워 어느 칸도 빠지지 않는다.
   * 폼에 없는 것(입금 확인 · 도면 상태 · PUSH 기록 …)은 서버에서 막 불러온 화면 사본을 그대로 쓴다 — 작업본에 든 것은
   * 쓰던 때의 옛 값이다. 새 주문과 초안은 작업본이 전부라 거기서 가져온다.
   */
  function applyLocalSnapshot(snap) {
    if (!snap || !snap.payload) return;
    var mine = snap.payload.structured_data || {};
    var saved = (!window.erpIsDraftBackedOrder() && window.__erpLastStructuredData) || mine;
    var sd = Object.assign({}, mine, {
      workflow: { stage: restoredStage((saved.workflow || {}).stage, (mine.workflow || {}).stage, snap.base_stage) },
      shipment: {
        construction_workers: (mine.shipment || {}).construction_workers,
        item_workers: (saved.shipment || {}).item_workers,
      },
    });
    window.erpCarryLocalOnlyKeys(sd, saved); // '도면 없음' 칸은 도면 상태를 보고 잠근다

    window.erpFillOrderForm(Object.assign({}, snap.payload, { structured_data: sd }));
    window._erpUpdatePaymentConfirmUI("deposit", saved.payment || {});
    window._erpUpdatePaymentConfirmUI("balance", saved.payment || {});
    window.erpBindAutosizeTextareas(document.getElementById("erp-order") || document);

    // 견적서에 손으로 넣은 줄은 폼 칸이 아니라 화면 사본에 있다.
    if (mine.estimate_preview) saved.estimate_preview = mine.estimate_preview;
    window.__erpLastStructuredData = saved;
    window.__erpStructuredLoadSucceeded = true;
    if (typeof window.erpInvalidateEstimateCache === "function") window.erpInvalidateEstimateCache();
  }

  /**
   * 이어쓸 때 보여 줄 단계. 쓰던 사람이 한 칸 올려 둔 것만 살리고, 그 밖에는 지금 서버 단계다(저장할 때와 같은 규칙).
   * 작업본의 단계가 쓰던 때의 서버 단계(baseStage) 그대로면 단계는 안 건드린 것이다.
   */
  function restoredStage(savedStage, mineStage, baseStage) {
    var raised = mineStage !== baseStage
      && window.FOMS_STAGE_OVERRIDE.classifyMove(savedStage, mineStage) === "advance";
    return raised ? mineStage : savedStage || mineStage || "";
  }

  /** 새 주문: 쓰다 만 초안이 있으면 안내한다. 안내했으면 true 로 끝나는 약속을 돌려준다. */
  function offerAddDraft() {
    if (!isAddDraftMode()) return Promise.resolve(false);
    // 서버 draft 우선(교차기기/내구).
    return fetch(GET_DRAFT_URL + "?draft_token=" + encodeURIComponent(draftToken()), {
      credentials: "same-origin",
    })
      .then(function (res) {
        return res.json();
      })
      .then(function (data) {
        var draft = data && data.success && data.draft;
        // 답하기 전에 이 화면에서 쓰기 시작한 초안은 지금 쓰는 글이라 안내하지 않는다.
        if (draft && draft.has_content && draft.order_id !== window.ORDER_ID) {
          // 브라우저에는 대개 그 초안의 사본이 남아 있다. 사본은 치우고, 서버에 못 간 글만 기다리게 둔다 — 다른 글이거나,
          // 연결이 끊긴 동안 그 초안에 더 쓴 글(newer)이다.
          var isCopy = function (snap) {
            return snap.order_id === draft.order_id || snap.payload.draft_token === draft.draft_token;
          };
          collectWaiting(function (snap) {
            return hasMeaningfulContent(snap.payload) && (!isCopy(snap) || snap.ts > draft.updated_at_ms);
          });
          var newer = _waiting.filter(isCopy)[0];
          showRestoreBanner("server", {
            order_id: draft.order_id,
            newer: newer,
            timeText: relTime(newer ? newer.ts : draft.updated_at_ms || draft.updated_at),
          });
          return true;
        }
        return offerLocalDrafts(); // 서버 draft 없음 → localStorage 폴백.
      })
      .catch(offerLocalDrafts);
  }

  /** 새 주문: 서버에 못 간 작업본이 이 브라우저에 있으면 안내한다. */
  function offerLocalDrafts() {
    collectWaiting(function (snap) { return hasMeaningfulContent(snap.payload); });
    return offerWaiting();
  }

  /**
   * 옛 화면이 남긴, 믿을 수 없는 작업본인가. 옛 화면은 단가 묶음이 붙는 주문이면 열어 보기만 해도 작업본을
   * 남겼다. 그사이 다른 직원이 주문을 고쳤으면 진짜로 고치던 내용인지 구별할 수 없고, 이어쓰면 다른 직원이
   * 고친 내용이 되돌아가므로 버린다.
   */
  function isOldFalseEditSnap(snap) {
    return snap.format !== EDIT_SNAP_FORMAT && hasItemPricing(snap.payload);
  }

  /**
   * 편집 모드: 저장하지 않고 나간 작업본이 있으면 안내한다. 지난번에 답을 안 한 것도 함께 본다.
   */
  function maybeOfferEditRestore() {
    if (!isEditMode()) return;
    if (!_editBaselineJson) captureEditBaseline();
    collectWaiting(function (snap) { return !isOldFalseEditSnap(snap) && isEditPayloadDirty(snap.payload); });
    offerWaiting();
  }

  /**
   * 브라우저에 적힌 작업본 가운데 안내할 것(keep)을 모아 기다리는 자리로 옮긴다 — 쓰는 자리에 그대로 두면 이 화면이
   * 새로 쓴 것을 적거나 지울 때 함께 사라진다. 이 화면이 이미 적은 것은 지금 쓰는 글이라 그 자리에 둔다.
   */
  function collectWaiting(keep) {
    var working = readJson(workStorageKey());
    var writers = [];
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
  function offerWaiting() {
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

  /** 두 값이 같은가. 품목의 단가 묶음(pricing)은 읽을 때마다 시각이 새로 찍혀서 빼고 본다. */
  function sameValue(a, b) {
    function plain(value) { return JSON.stringify(value, function (key, one) { return key === "pricing" ? undefined : one; }); }
    return plain(a) === plain(b);
  }

  /** 답을 기다리는 글(mine)에서 쓰던 사람이 안 건드린 칸(before 와 같은 칸)을 방금 저장한 값(saved)으로 바꾼다. 둘 다 고친 칸은 clashes 에 담는다. */
  function takeSavedCells(mine, before, saved, clashes) {
    if (sameValue(mine, before)) return saved;
    if (![mine, before, saved].every(function (one) { return one && typeof one === "object" && !Array.isArray(one); })) {
      if (!sameValue(saved, before) && !sameValue(saved, mine)) clashes.push(mine);
      return mine;
    }
    var out = {};
    Object.keys(Object.assign({}, saved, mine)).forEach(function (key) {
      out[key] = takeSavedCells(mine[key], before[key], saved[key], clashes);
    });
    return out;
  }

  /**
   * edit: 저장이 끝나면 작업본을 정리한다. 이 화면이 적은 것은 저장했으니 지운다 — 같은 주문을 연 다른 창이 안내하며
   * 기다리는 자리로 옮겨 둔 것까지. 답을 안 한 안내의 작업본은 남기고, 방금 저장한 것을 그 글에 옮겨 적는다 — 안
   * 옮기면 이어쓴 뒤 저장할 때 방금 저장한 것이 옛 값으로 되돌아간다. 번호도 옮긴다. 안 옮기면 고친 다른 사람이
   * 없는데 '다른 사용자가 먼저 수정했습니다'라고 묻는다. 같은 칸을 둘 다 고쳤을 때는 그대로 두어 묻게 한다.
   */
  function settleEditSnaps() {
    clearEditLocal();
    var before = JSON.parse(_editBaselineJson || "null");
    var saved = JSON.parse(_savingJson || "null");
    updateWaiting(function (snap) {
      if (isMine(snap)) return null;
      var clashes = [];
      if (before && saved) snap.payload = takeSavedCells(snap.payload, before, saved, clashes);
      if (!clashes.length && snap.base_version === _versionBeforeSave) snap.base_version = window.__erpLastMutationVersion;
      return snap;
    });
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
    var working = readJson(editLocalStorageKey());
    if (working && working.base_version === from) {
      try { localStorage.setItem(editLocalStorageKey(), JSON.stringify(move(working))); } catch (e) {}
    }
    updateWaiting(move);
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
      var tries = 0;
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

  /** 탭 복귀 시 서버 재조회로 DOM을 덮어써도 되는지 판단하기 위한 dirty 신호.
   *  미저장 편집이 있으면 true → 호출측이 재조회를 스킵해 입력을 보존한다.
   *  데이터 보존 우선: 불확실하면 dirty로 본다(false negative=유실이 최악).
   *  단가 묶음이 붙은 주문은 열어 보기만 해도 true 다. 그래야 탭을 오갈 때 폼을 다시 그리지 않아 펼쳐 둔
   *  제품과 쓰던 할인 줄이 남고, PUSH 가 먼저 저장해서 다른 직원이 고쳤는지 서버가 본다. */
  function isDirty() {
    try {
      var payload = collectPayload();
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

  window.__ERP_AUTOSAVE_BOUND = true;
  window.fomsErpAutosave = { clearLocal: clearLocal, saveServer: saveServer, start: start, isDirty: isDirty, hasUnsavedEdits: hasUnsavedEdits, recaptureBaseline: recaptureBaseline, followRecordVersion: followRecordVersion };

  // erp-order-shared.js가 surface를 준비한 뒤 시작. ERP 탭이 늦게 활성화되는
  // 경우(?open=erp-order 아님)도 탭 최초 표시에서 start.
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
  document.getElementById("erp-order-tab")?.addEventListener("shown.bs.tab", start);
})();
