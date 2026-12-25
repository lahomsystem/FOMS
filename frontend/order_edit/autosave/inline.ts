/** 주문서의 칸을 고치면 그 자리에서 바로 저장한다. */

const DEBOUNCE_MS = 400;
const UNDO_MS = 5000;
let updatedAt = null;
let orderId = null;
const undoTimer = null;

const FIELD_MAP = {
  "erp-customer-phone": { path: "parties.customer.phone", critical: true },
  "erp-address": { path: "site.address_full", critical: true },
  "erp-measurement-date": { path: "schedule.measurement.date", critical: true },
  "erp-construction-date": { path: "schedule.construction.date", critical: true },
};

const ITEM_FIELDS = {
  internal: { critical: false },
  color: { critical: false },
  option_detail: { critical: false },
  handle: { critical: false },
  misc: { critical: false },
  extra_input: { critical: false },
  price: { critical: true },
  measurement_date: { critical: true },
  construction_date: { critical: true },
};

function toast(message, undoFn) {
  let el = document.getElementById("foms-inline-toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "foms-inline-toast";
    el.className = "foms-inline-toast";
    document.body.appendChild(el);
  }
  el.innerHTML = "";
  el.appendChild(document.createTextNode(message));
  if (undoFn) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "foms-inline-toast__undo";
    btn.textContent = "실행 취소";
    btn.addEventListener("click", function () {
      undoFn();
      el.classList.remove("is-visible");
    });
    el.appendChild(btn);
  }
  el.classList.add("is-visible");
  setTimeout(function () {
    el.classList.remove("is-visible");
  }, undoFn ? UNDO_MS : 2200);
}

function patchField(fieldPath, value, previousValue, critical) {
  const url = "/api/orders/" + orderId + "/structured/fields";
  const options = {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-If-Match": updatedAt || "",
    },
    body: JSON.stringify({ field: fieldPath, value: value }),
  };
  if (!navigator.onLine && window.fomsOfflineEnqueueRequest) {
    return window.fomsOfflineEnqueueRequest(url, options).then(function () {
      toast("오프라인 저장됨 · 연결 시 동기화");
      return true;
    });
  }
  return fetch(url, options)
    .then(function (res) {
      return res.json().then(function (data) {
        return { status: res.status, data: data };
      });
    })
    .then(function (result) {
      if (result.status === 409) {
        window.alert("다른 기기에서 변경되었습니다. 새로고침 후 다시 시도해주세요.");
        return false;
      }
      if (!result.data || !result.data.success) {
        toast("저장 실패");
        return false;
      }
      updatedAt = result.data.structured_updated_at || updatedAt;
      if (critical && previousValue !== undefined) {
        if (undoTimer) clearTimeout(undoTimer);
        toast("저장됨", function () {
          patchField(fieldPath, previousValue, undefined, false);
        });
      } else {
        toast("저장됨");
      }
      // ORDER-REASON-00: 인라인은 blur 자동저장이라 모달을 띄우지 않는다 — 배너로 받는다.
      if (result.data.change_reason_required === true && result.data.change_set) {
        document.dispatchEvent(new CustomEvent("foms:change-reason-required", {
          detail: { orderId: orderId, changeSet: result.data.change_set, mode: "inline" },
        }));
      }
      if (fieldPath.indexOf("items.") === 0) {
        const parts = fieldPath.split(".");
        const itemIndex = Number(parts[1]);
        if (!Number.isNaN(itemIndex)) {
          document.dispatchEvent(
            new CustomEvent("foms-inline-saved", { detail: { field: fieldPath, itemIndex: itemIndex } })
          );
        }
      }
      return true;
    })
    .catch(function () {
      if (window.fomsOfflineEnqueueRequest) {
        return window.fomsOfflineEnqueueRequest(url, options).then(function () {
          toast("오프라인 저장됨 · 연결 시 동기화");
          return true;
        });
      }
      toast("저장 실패");
      return false;
    });
}

function itemIndexFromRow(row) {
  const rows = Array.prototype.slice.call(
    document.querySelectorAll("#erp-items .card, #erp-items .erp-item-row, #erp-items > div")
  );
  return Math.max(0, rows.indexOf(row));
}

function bindHeaderFields(root) {
  Object.keys(FIELD_MAP).forEach(function (id) {
    const el = document.getElementById(id);
    if (!el) return;
    const meta = FIELD_MAP[id];
    el.setAttribute("data-foms-inline", meta.path);
    if (meta.critical) {
      el.setAttribute("data-foms-inline-critical", "1");
      const wrap = el.closest(".col-md-6, .col-md-4, .col-12") || el.parentElement;
      if (wrap && !wrap.querySelector(".foms-inline-save-btn")) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "foms-btn foms-btn--sm foms-inline-save-btn";
        btn.textContent = "저장";
        btn.addEventListener("click", function () {
          patchField(meta.path, el.value, el.dataset.fomsInlinePrev || el.defaultValue, true);
        });
        wrap.appendChild(btn);
      }
      el.addEventListener("focus", function () {
        el.dataset.fomsInlinePrev = el.value;
      });
    } else {
      el.addEventListener("blur", function () {
        patchField(meta.path, el.value);
      });
    }
  });
}

function bindItemDelegation() {
  const wrap = document.getElementById("erp-items");
  if (!wrap) return;
  const debounceMap = {};
  wrap.addEventListener("blur", function (ev) {
    const target = ev.target;
    if (!target || !target.dataset || !target.dataset.erp) return;
    const key = target.dataset.erp;
    if (!ITEM_FIELDS[key]) return;
    const row =
      target.closest(".card") ||
      target.closest(".erp-item-row") ||
      target.closest("[data-item-index]") ||
      target.closest("#erp-items > div");
    if (!row) return;
    const idx = itemIndexFromRow(row);
    const path = "items." + idx + "." + key;
    target.setAttribute("data-foms-inline", path);
    if (ITEM_FIELDS[key].critical) {
      target.setAttribute("data-foms-inline-critical", "1");
      return;
    }
    const timerKey = path;
    if (debounceMap[timerKey]) clearTimeout(debounceMap[timerKey]);
    debounceMap[timerKey] = setTimeout(function () {
      patchField(path, target.value);
    }, DEBOUNCE_MS);
  }, true);

  wrap.addEventListener("click", function (ev) {
    const btn = ev.target.closest("[data-foms-inline-save-item]");
    if (!btn) return;
    const row = btn.closest(".card, .erp-item-row, #erp-items > div");
    if (!row) return;
    const idx = itemIndexFromRow(row);
    row.querySelectorAll("[data-erp]").forEach(function (input) {
      const key = input.dataset.erp;
      if (!ITEM_FIELDS[key] || !ITEM_FIELDS[key].critical) return;
      const prev = input.dataset.fomsInlinePrev || "";
      patchField("items." + idx + "." + key, input.value, prev, true);
    });
  });

  wrap.addEventListener("focusin", function (ev) {
    const target = ev.target;
    if (!target || !target.dataset || !target.dataset.erp) return;
    if (ITEM_FIELDS[target.dataset.erp] && ITEM_FIELDS[target.dataset.erp].critical) {
      target.dataset.fomsInlinePrev = target.value;
    }
  });
}

function loadUpdatedAt() {
  return fetch("/api/orders/" + orderId + "/structured", { credentials: "same-origin" })
    .then(function (res) {
      return res.json();
    })
    .then(function (body) {
      if (body && body.success) {
        updatedAt = body.structured_updated_at || null;
      }
    })
    .catch(function () {
      /* optional */
    });
}

function init() {
  const config = document.getElementById("erp-order-config");
  if (!config || config.getAttribute("data-foms-inline-enabled") !== "true") {
    return;
  }
  orderId = Number(config.getAttribute("data-order-id") || 0);
  if (!orderId) return;

  document.body.classList.add("foms-inline-enabled");
  const root = document.getElementById("erp-order") || document;
  let onboarding = document.getElementById("foms-inline-onboarding");
  if (!onboarding) {
    onboarding = document.createElement("div");
    onboarding.id = "foms-inline-onboarding";
    onboarding.className = "foms-inline-onboarding";
    onboarding.textContent =
      "일반 필드는 입력 후 자동 저장됩니다. 금액·일정·연락처·주소는 저장 버튼을 눌러주세요.";
    const formPane = root.querySelector("#erp-form");
    if (formPane) formPane.prepend(onboarding);
  }

  loadUpdatedAt().then(function () {
    bindHeaderFields(root);
    bindItemDelegation();
    if (window.fomsProductItem && window.fomsProductItem.init) {
      window.fomsProductItem.init(root);
    }
  });
}

export function startInlineEdit(): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
}
