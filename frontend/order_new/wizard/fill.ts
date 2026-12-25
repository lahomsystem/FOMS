/** 초안의 값을 마법사의 칸에 채운다. */
import { formatDepositDisplay, parseAmount, recalcWizardAmounts } from './amounts';
import { readChecked } from './collect';
import { applyProducts } from './product-cards';

// 하위 입력(지방주문 구분·긴급 사유)은 상위 체크가 켜졌을 때만 노출한다.
export function syncFlagFieldVisibility(root) {
  const regional = readChecked(root.querySelector("#wiz-flag-regional"));
  const regionalField = root.querySelector("#wiz-regional-type-field");
  if (regionalField) {
    regionalField.hidden = !regional;
  }
  if (!regional) {
    const typeEl = root.querySelector("#wiz-regional-construction-type");
    if (typeEl) typeEl.value = "";
    const loadEl = root.querySelector("#wiz-load-date");
    if (loadEl) loadEl.value = "";
  }
  const urgent = readChecked(root.querySelector("#wiz-flag-urgent"));
  const urgentField = root.querySelector("#wiz-urgent-reason-field");
  if (urgentField) {
    urgentField.hidden = !urgent;
  }
  if (!urgent) {
    const reasonEl = root.querySelector("#wiz-urgent-reason");
    if (reasonEl) reasonEl.value = "";
  }
}

function applyFlags(root, flags) {
  if (!flags) {
    return;
  }
  const map = {
    "#wiz-flag-regional": !!flags.regional_order,
    "#wiz-flag-factory2": !!flags.factory2,
    "#wiz-flag-urgent": !!flags.urgent,
  };
  Object.keys(map).forEach(function (sel) {
    const el = root.querySelector(sel);
    if (el) el.checked = map[sel];
  });
  const typeEl = root.querySelector("#wiz-regional-construction-type");
  if (typeEl && flags.regional_construction_type) {
    typeEl.value = flags.regional_construction_type;
  }
  const reasonEl = root.querySelector("#wiz-urgent-reason");
  if (reasonEl && flags.urgent_reason) {
    reasonEl.value = flags.urgent_reason;
  }
  syncFlagFieldVisibility(root);
}

export function applyPayload(root, payload, draftKey, scheduleSave) {
  const data = (payload && payload.data) || {};
  applyBasic(root, data);
  applyProducts(root, data.items, draftKey, scheduleSave);
  applySchedule(root, data.schedule);
  applyFlags(root, data.flags);
  applyPayment(root, data);
}

function applyBasic(root, data) {
  if (!data) return;
  const map = {
    "#wiz-customer-name": data.customer_name,
    "#wiz-phone": data.phone,
    "#wiz-orderer": data.orderer,
    "#wiz-address": data.address,
    "#wiz-received-date": data.received_date,
  };
  Object.keys(map).forEach(function (sel) {
    const el = root.querySelector(sel);
    if (el && map[sel]) {
      el.value = map[sel];
      // combo(발주사 등) 표시 컨트롤이 canonical 값으로 재동기화되도록 알림.
      el.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });
}

function applyPayment(root, data) {
  if (!data) return;
  const depositEl = root.querySelector("#wiz-deposit-amount");
  if (depositEl) {
    const depositRaw = data.deposit != null ? String(data.deposit).trim() : "";
    depositEl.value = depositRaw ? formatDepositDisplay(parseAmount(depositRaw)) : "";
  }
  recalcWizardAmounts(root);
}

function applySchedule(root, schedule) {
  if (!schedule) return;
  const map = {
    "#wiz-measurement-date": schedule.measurement_date,
    "#wiz-measurement-time": schedule.measurement_time,
    "#wiz-construction-date": schedule.construction_date,
    "#wiz-construction-time": schedule.construction_time,
    "#wiz-sales-manager": schedule.sales_manager,
    "#wiz-construction-manager": schedule.construction_manager,
    "#wiz-load-date": schedule.load_date,
    "#wiz-notes": schedule.notes,
  };
  Object.keys(map).forEach(function (sel) {
    const el = root.querySelector(sel);
    if (el && map[sel]) {
      el.value = map[sel];
      // 시간 combo의 표시 select/custom이 canonical 값으로 재동기화되도록 알림.
      el.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });
}

export function applyAlpineErrors(root, errorMap) {
  if (!window.Alpine || typeof Alpine.$data !== "function") {
    return;
  }
  const data = Alpine.$data(root);
  if (!data || typeof data.errors !== "object") {
    return;
  }
  data.errors = errorMap || {};
}

export function clearAlpineErrors(root) {
  applyAlpineErrors(root, {});
}
