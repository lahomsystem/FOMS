/** 초안의 값을 마법사의 칸에 채운다. */
import { ask } from '../../shell/hub';
import { formatDepositDisplay, parseAmount, recalcWizardAmounts } from './amounts';
import { readChecked } from './collect';
import { applyProducts } from './product-cards';
import type { Field, SaveDraft, SavedData, SavedPayload } from './types';

/** 화면의 오류 글을 들고 있는 Alpine 가운데 여기서 쓰는 것. */
interface AlpineData {
  $data?: (root: Element) => { errors?: Record<string, string> | null } | null | undefined;
}

function showOnlyIf(root: Element, selector: string, shown: boolean): void {
  const box = root.querySelector<HTMLElement>(selector);
  if (box) box.hidden = !shown;
}

function setValue(root: Element, selector: string, value: string): void {
  const el = root.querySelector<Field>(selector);
  if (el) el.value = value;
}

/** 지방주문 구분 · 상차일 · 긴급 사유는 체크가 켜졌을 때만 보이고, 끄면 비운다. */
export function syncFlagFieldVisibility(root: Element): void {
  const regional = readChecked(root.querySelector<HTMLInputElement>("#wiz-flag-regional"));
  showOnlyIf(root, "#wiz-regional-type-field", regional);
  if (!regional) {
    setValue(root, "#wiz-regional-construction-type", "");
    setValue(root, "#wiz-load-date", "");
  }
  const urgent = readChecked(root.querySelector<HTMLInputElement>("#wiz-flag-urgent"));
  showOnlyIf(root, "#wiz-urgent-reason-field", urgent);
  if (!urgent) setValue(root, "#wiz-urgent-reason", "");
}

function setChecked(root: Element, selector: string, on: boolean | undefined): void {
  const el = root.querySelector<HTMLInputElement>(selector);
  if (el) el.checked = !!on;
}

function applyFlags(root: Element, flags: SavedData['flags']): void {
  if (!flags) return;
  setChecked(root, "#wiz-flag-regional", flags.regional_order);
  setChecked(root, "#wiz-flag-factory2", flags.factory2);
  setChecked(root, "#wiz-flag-urgent", flags.urgent);
  if (flags.regional_construction_type) {
    setValue(root, "#wiz-regional-construction-type", flags.regional_construction_type);
  }
  if (flags.urgent_reason) setValue(root, "#wiz-urgent-reason", flags.urgent_reason);
  syncFlagFieldVisibility(root);
}

export function applyPayload(
  root: Element, payload: SavedPayload | null | undefined, draftKey: string, scheduleSave: SaveDraft,
): void {
  const data = payload?.data || {};
  applyBasic(root, data);
  applyProducts(root, data.items, draftKey, scheduleSave);
  applySchedule(root, data.schedule);
  applyFlags(root, data.flags);
  applyPayment(root, data);
}

/** 값이 있는 칸만 채운다. 발주사 · 시간처럼 따로 보여 주는 칸이 따라오게 바뀌었다고 알린다. */
function fillFields(root: Element, values: Record<string, string | undefined>): void {
  for (const [selector, value] of Object.entries(values)) {
    const el = root.querySelector<Field>(selector);
    if (!el || !value) continue;
    el.value = value;
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }
}

function applyBasic(root: Element, data: SavedData): void {
  fillFields(root, {
    "#wiz-customer-name": data.customer_name,
    "#wiz-phone": data.phone,
    "#wiz-orderer": data.orderer,
    "#wiz-address": data.address,
    "#wiz-received-date": data.received_date,
  });
}

function applyPayment(root: Element, data: SavedData): void {
  const deposit = String(data.deposit ?? "").trim();
  setValue(root, "#wiz-deposit-amount", deposit ? formatDepositDisplay(parseAmount(deposit)) : "");
  recalcWizardAmounts(root);
}

function applySchedule(root: Element, schedule: SavedData['schedule']): void {
  if (!schedule) return;
  fillFields(root, {
    "#wiz-measurement-date": schedule.measurement_date,
    "#wiz-measurement-time": schedule.measurement_time,
    "#wiz-construction-date": schedule.construction_date,
    "#wiz-construction-time": schedule.construction_time,
    "#wiz-sales-manager": schedule.sales_manager,
    "#wiz-construction-manager": schedule.construction_manager,
    "#wiz-load-date": schedule.load_date,
    "#wiz-notes": schedule.notes,
  });
}

export function applyAlpineErrors(root: Element, errorMap: Record<string, string>): void {
  const data = ask<AlpineData>('Alpine')?.$data?.(root);
  if (!data || typeof data.errors !== "object") return;
  data.errors = errorMap;
}

export function clearAlpineErrors(root: Element): void {
  applyAlpineErrors(root, {});
}
