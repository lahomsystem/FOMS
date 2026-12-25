/** 주문 칸을 고칠 때 문서에 넣는다. */
import { recomputeTotals } from './amounts';
import type { Fields } from './model';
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

/** 양식에서 값을 고칠 수 있는 칸. */
export type FieldInput = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

/** 칸 하나를 고쳤을 때 할 일. */
type FieldEdit = (value: string, input: FieldInput) => void;

/** 양식 안에서 일어난 일인가. */
export function withinForm(target: EventTarget | null): target is Element {
  return target instanceof Element && !!target.closest("[data-foms-tmf]");
}

function isChecked(input: FieldInput): boolean {
  return input instanceof HTMLInputElement && input.checked;
}

/** 발주사 칸 셋(직접 입력 체크 · 고르는 칸 · 적는 칸)을 함께 보고 이름을 정한다. */
function applyOrdererEdit(): void {
  const form = formEl();
  if (!form) return;
  const direct = form.querySelector<HTMLInputElement>('[data-tmf-field="orderer_direct"]');
  const isDirect = !!direct?.checked;
  state.ordererDirect = isDirect;
  const selWrap = form.querySelector<HTMLElement>('[data-tmf-orderer-wrap="select"]');
  const dirWrap = form.querySelector<HTMLElement>('[data-tmf-orderer-wrap="direct"]');
  if (selWrap) selWrap.hidden = isDirect;
  if (dirWrap) dirWrap.hidden = !isDirect;
  const sel = form.querySelector<HTMLSelectElement>('[data-tmf-field="orderer_select"]');
  const inp = form.querySelector<HTMLInputElement>('[data-tmf-field="orderer"]');
  ensureParty("orderer").name = (isDirect ? inp?.value.trim() : sel?.value) ?? "";
}

function applyCustomerName(value: string): void {
  ensureParty("customer").name = value;
  const nameEl = chromeQuery("[data-foms-tablet-measure-context-name]");
  if (nameEl) nameEl.textContent = value || "-";
}

// 컴퓨터 화면의 주문 편집처럼 두 주소 칸에 같은 글을 넣고, 상세 주소는 비워 둔다.
function applySiteAddress(value: string): void {
  const site = ensureSite();
  site.address_full = value;
  site.address_main = value;
  if (site.address_detail == null) site.address_detail = "";
}

function applyProductName(value: string): void {
  const item = itemsList()[state.activeItem];
  if (item) item.product_name = value;
  const chip = formEl()?.querySelector('[data-tmf-item="' + state.activeItem + '"]');
  if (chip) chip.textContent = state.activeItem + 1 + ". " + (value || "제품 " + (state.activeItem + 1));
}

/** 특이사항 칸. 글이 있는지에 따라 배지도 바뀐다. */
function noteEdit(key: string): FieldEdit {
  return (value) => {
    ensureNotesObj()[key] = value;
    refreshBadges();
    refreshNotesBadge();
  };
}

function fillConstructionRaw(schedule: Fields): void {
  if (schedule.raw == null) schedule.raw = "";
}

function constructionEdit(key: "date" | "time"): FieldEdit {
  return (value) => {
    const schedule = ensureConstructionSchedule();
    schedule[key] = value;
    fillConstructionRaw(schedule);
  };
}

function amountTextEdit(key: "freeText" | "cashReceipt" | "balanceNote"): FieldEdit {
  return (value) => {
    state.amounts[key] = value;
    recomputeTotals();
  };
}

function applyTimeSelect(group: "measurement" | "construction", select: FieldInput): void {
  const schedule = group === "measurement" ? ensureMeasurementSchedule() : ensureConstructionSchedule();
  const form = formEl();
  const directWrap = form?.querySelector<HTMLElement>('[data-tmf-time-direct="' + group + '"]');
  const directInput = form?.querySelector<HTMLInputElement>('[data-tmf-field="' + group + '_time"]');
  const isDirect = select.value === "__direct__";
  if (directWrap) directWrap.hidden = !isDirect;
  schedule.time = isDirect ? directInput?.value ?? "" : select.value;
  if (group === "construction") fillConstructionRaw(schedule);
}

/** 지방 주문을 끄면 시공 구분도 비운다. */
function applyRegionalToggle(checked: boolean): void {
  state.top.is_regional = checked;
  const form = formEl();
  const field = form?.querySelector<HTMLElement>("[data-tmf-ctype-field]");
  const sel = form?.querySelector<HTMLSelectElement>('[data-tmf-field="construction_type"]');
  if (field) field.hidden = !checked;
  if (sel) sel.disabled = !checked;
  if (checked) return;
  if (sel) sel.value = "";
  state.top.construction_type = "";
}

/** 긴급을 끄면 긴급 사유도 비운다. */
function applyUrgentToggle(checked: boolean): void {
  ensureFlags().urgent = checked;
  const form = formEl();
  const field = form?.querySelector<HTMLElement>("[data-tmf-urgent-field]");
  if (field) field.hidden = !checked;
  if (checked) return;
  const reason = form?.querySelector<HTMLInputElement>('[data-tmf-field="urgent_reason"]');
  if (reason) reason.value = "";
  ensureFlags().urgent_reason = "";
}

/** 칸 이름(data-tmf-field)마다 할 일. */
const FIELD_EDITS = new Map<string, FieldEdit>([
  ["customer_name", applyCustomerName],
  ["customer_phone", (value) => { ensureParty("customer").phone = value; }],
  ["site_address", applySiteAddress],
  ["orderer", applyOrdererEdit],
  ["orderer_select", applyOrdererEdit],
  ["orderer_direct", applyOrdererEdit],
  ["manager", (value) => { ensureParty("manager").name = value; }],
  ["construction_workers", (value) => { ensureShipment().construction_workers = normalizeConstructionWorkers(value); }],
  ["workflow_stage", (value) => { ensureWorkflow().stage = value; }],
  ["product_name", applyProductName],
  ["notes", (value) => { state.notes = value; refreshNotesBadge(); }],
  ["phone_note", noteEdit("phone_note")],
  ["address_note", noteEdit("address_note")],
  ["measurement_note", noteEdit("measurement_note")],
  ["measurement_date", (value) => { ensureMeasurementSchedule().date = value; }],
  ["measurement_time_select", (_value, input) => { applyTimeSelect("measurement", input); }],
  ["measurement_time", (value) => { ensureMeasurementSchedule().time = value; }],
  ["construction_date", constructionEdit("date")],
  ["construction_time_select", (_value, input) => { applyTimeSelect("construction", input); }],
  ["construction_time", constructionEdit("time")],
  ["received_date", (value) => { state.top.received_date = value; }],
  ["received_time", (value) => { state.top.received_time = value; }],
  ["self_measurement", (_value, input) => { state.top.is_self_measurement = isChecked(input); }],
  ["regional", (_value, input) => { applyRegionalToggle(isChecked(input)); }],
  ["construction_type", (value) => { state.top.construction_type = value; }],
  ["urgent", (_value, input) => { applyUrgentToggle(isChecked(input)); }],
  ["urgent_reason", (value) => { ensureFlags().urgent_reason = value; }],
  ["factory2", (_value, input) => { ensureFlags().factory2 = isChecked(input); }],
  ["__free_text__", amountTextEdit("freeText")],
  ["__cash_receipt__", amountTextEdit("cashReceipt")],
  ["__balance_note__", amountTextEdit("balanceNote")],
]);

/** 고친 칸을 문서에 넣고 자동 저장을 건다. 모르는 칸이면 아무것도 하지 않는다. */
export function applyFieldEdit(field: string, input: FieldInput): void {
  const edit = FIELD_EDITS.get(field);
  if (!edit) return;
  edit(input.value, input);
  scheduleAutosave();
}
