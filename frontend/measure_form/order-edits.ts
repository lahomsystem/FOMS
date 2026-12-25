/** 주문 칸을 고칠 때 문서에 넣는다. */
import { recomputeTotals } from './amounts';
import { refreshNotesBadge } from './order-cards';
import { refreshBadges } from './order-flags';
import {
  ensureConstructionSchedule,
  ensureFlags,
  ensureMeasurementSchedule,
  ensureNotesObj,
  ensureParty,
  ensureShipment,
  ensureSite,
  ensureWorkflow,
  itemsList,
  normalizeConstructionWorkers,
} from './order-values';
import { scheduleAutosave } from './save';
import { chromeQuery, formEl, state } from './state';

// ── 위임 이벤트(싱글턴 가드 하 1회 바인딩) ─────────────────────────
function withinForm(target) {
  return target && target.closest && target.closest("[data-foms-tmf]");
}

function applyOrdererEdit() {
  const form = formEl();
  if (!form) return;
  const direct = form.querySelector('[data-tmf-field="orderer_direct"]');
  const sel = form.querySelector('[data-tmf-field="orderer_select"]');
  const inp = form.querySelector('[data-tmf-field="orderer"]');
  const selWrap = form.querySelector('[data-tmf-orderer-wrap="select"]');
  const dirWrap = form.querySelector('[data-tmf-orderer-wrap="direct"]');
  const isDirect = !!(direct && direct.checked);
  state.ordererDirect = isDirect;
  if (selWrap) selWrap.hidden = isDirect;
  if (dirWrap) dirWrap.hidden = !isDirect;
  const val = isDirect ? (inp ? inp.value.trim() : "") : sel ? sel.value : "";
  ensureParty("orderer").name = val;
}

function applyFieldEdit(field, input) {
  const v = input.value;
  switch (field) {
    case "customer_name":
      ensureParty("customer").name = v;
      const nameEl = chromeQuery("[data-foms-tablet-measure-context-name]");
      if (nameEl) nameEl.textContent = v || "-";
      break;
    case "customer_phone":
      ensureParty("customer").phone = v;
      break;
    case "site_address":
      const site = ensureSite();
      site.address_full = v;
      site.address_main = v; // PC 미러(address_main=address_full, detail 공란).
      if (site.address_detail == null) site.address_detail = "";
      break;
    case "orderer":
    case "orderer_select":
    case "orderer_direct":
      applyOrdererEdit();
      break;
    case "manager":
      ensureParty("manager").name = v;
      break;
    case "construction_workers":
      ensureShipment().construction_workers = normalizeConstructionWorkers(v);
      break;
    case "workflow_stage":
      ensureWorkflow().stage = v;
      break;
    case "product_name":
      const it = itemsList()[state.activeItem];
      if (it) it.product_name = v;
      const chip = formEl() && formEl().querySelector('[data-tmf-item="' + state.activeItem + '"]');
      if (chip) chip.textContent = state.activeItem + 1 + ". " + (v || "제품 " + (state.activeItem + 1));
      break;
    case "notes":
      state.notes = v;
      refreshNotesBadge();
      break;
    case "phone_note":
      ensureNotesObj().phone_note = v;
      refreshBadges();
      refreshNotesBadge();
      break;
    case "address_note":
      ensureNotesObj().address_note = v;
      refreshBadges();
      refreshNotesBadge();
      break;
    case "measurement_note":
      ensureNotesObj().measurement_note = v;
      refreshBadges();
      refreshNotesBadge();
      break;
    case "measurement_date":
      ensureMeasurementSchedule().date = v;
      break;
    case "measurement_time_select":
      applyTimeSelect("measurement", input);
      break;
    case "measurement_time":
      ensureMeasurementSchedule().time = v;
      break;
    case "construction_date":
      const cs = ensureConstructionSchedule();
      cs.date = v;
      if (cs.raw == null) cs.raw = "";
      break;
    case "construction_time_select":
      applyTimeSelect("construction", input);
      break;
    case "construction_time":
      const cs2 = ensureConstructionSchedule();
      cs2.time = v;
      if (cs2.raw == null) cs2.raw = "";
      break;
    case "received_date":
      state.top.received_date = v;
      break;
    case "received_time":
      state.top.received_time = v;
      break;
    case "self_measurement":
      state.top.is_self_measurement = !!input.checked;
      break;
    case "regional":
      applyRegionalToggle(!!input.checked);
      break;
    case "construction_type":
      state.top.construction_type = v;
      break;
    case "urgent":
      applyUrgentToggle(!!input.checked);
      break;
    case "urgent_reason":
      ensureFlags().urgent_reason = v;
      break;
    case "factory2":
      ensureFlags().factory2 = !!input.checked;
      break;
    case "__free_text__":
      state.amounts.freeText = v;
      recomputeTotals();
      break;
    case "__cash_receipt__":
      state.amounts.cashReceipt = v;
      recomputeTotals();
      break;
    case "__balance_note__":
      state.amounts.balanceNote = v;
      recomputeTotals();
      break;
    default:
      return;
  }
  scheduleAutosave();
}

function applyTimeSelect(group, select) {
  const sch = group === "measurement" ? ensureMeasurementSchedule() : ensureConstructionSchedule();
  const form = formEl();
  const directWrap = form ? form.querySelector('[data-tmf-time-direct="' + group + '"]') : null;
  const directInput = form ? form.querySelector('[data-tmf-field="' + group + '_time"]') : null;
  if (select.value === "__direct__") {
    if (directWrap) directWrap.hidden = false;
    sch.time = directInput ? directInput.value : "";
  } else {
    if (directWrap) directWrap.hidden = true;
    sch.time = select.value;
  }
  if (group === "construction" && sch.raw == null) sch.raw = "";
}

function applyRegionalToggle(checked) {
  state.top.is_regional = checked;
  const form = formEl();
  const field = form ? form.querySelector("[data-tmf-ctype-field]") : null;
  const sel = form ? form.querySelector('[data-tmf-field="construction_type"]') : null;
  if (field) field.hidden = !checked;
  if (sel) sel.disabled = !checked;
  if (!checked) {
    if (sel) sel.value = "";
    state.top.construction_type = "";
  }
}

function applyUrgentToggle(checked) {
  ensureFlags().urgent = checked;
  const form = formEl();
  const field = form ? form.querySelector("[data-tmf-urgent-field]") : null;
  if (field) field.hidden = !checked;
  if (!checked) {
    const input = form ? form.querySelector('[data-tmf-field="urgent_reason"]') : null;
    if (input) input.value = "";
    ensureFlags().urgent_reason = "";
  }
}
