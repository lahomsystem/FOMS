/** 마법사의 칸에서 값을 모은다. */
import { ask } from '../../shell/hub';
import type {
  AttachmentReader, DraftBasic, DraftFlags, DraftItem, DraftSchedule, Field, SpecRow,
} from './types';

export function readValue(el: Field | null): string {
  return (el?.value ?? "").trim();
}

function readField(root: Element, selector: string): string {
  return readValue(root.querySelector<Field>(selector));
}

export function collectBasic(root: Element): DraftBasic {
  return {
    customer_name: readField(root, "#wiz-customer-name"),
    phone: readField(root, "#wiz-phone"),
    orderer: readField(root, "#wiz-orderer"),
    address: readField(root, "#wiz-address"),
    received_date: readField(root, "#wiz-received-date"),
  };
}

export function collectSchedule(root: Element): DraftSchedule {
  return {
    measurement_date: readField(root, "#wiz-measurement-date"),
    measurement_time: readField(root, "#wiz-measurement-time"),
    construction_date: readField(root, "#wiz-construction-date"),
    construction_time: readField(root, "#wiz-construction-time"),
    sales_manager: readField(root, "#wiz-sales-manager"),
    construction_manager: readField(root, "#wiz-construction-manager"),
    // 상차일은 지방주문에만 있다. 체크를 끄면 칸에 값이 남아 있어도 보내지 않는다.
    load_date: readChecked(root.querySelector<HTMLInputElement>("#wiz-flag-regional"))
      ? readField(root, "#wiz-load-date")
      : "",
    notes: readField(root, "#wiz-notes"),
  };
}

export function collectPayment(root: Element): { deposit: string } {
  return {
    deposit: readField(root, "#wiz-deposit-amount"),
  };
}

export function readChecked(el: HTMLInputElement | null): boolean {
  return !!el?.checked;
}

/** 주문 구분(지방주문 · 2공장 · 긴급)을 읽는다. 딸린 칸은 체크가 켜졌을 때만 읽는다. */
export function collectFlags(root: Element): DraftFlags {
  const regional = readChecked(root.querySelector<HTMLInputElement>("#wiz-flag-regional"));
  const urgent = readChecked(root.querySelector<HTMLInputElement>("#wiz-flag-urgent"));
  return {
    regional_order: regional,
    regional_construction_type: regional
      ? readField(root, "#wiz-regional-construction-type")
      : "",
    factory2: readChecked(root.querySelector<HTMLInputElement>("#wiz-flag-factory2")),
    urgent,
    urgent_reason: urgent ? readField(root, "#wiz-urgent-reason") : "",
  };
}

function readProductField(box: Element, name: string): string {
  return readField(box, `[data-product-field="${name}"]`);
}

/** 가로 칸에는 줄을 바꿔 적을 수 있어서, 줄바꿈을 빈칸 하나로 바꾼다. */
function readSpecWidth(row: Element): string {
  return readProductField(row, "spec_width").replace(/\s+/g, " ");
}

function collectSpecRows(card: Element): SpecRow[] {
  const rows = [...card.querySelectorAll("[data-spec-row]")].map((row) => ({
    spec_width: readSpecWidth(row),
    spec_depth: readProductField(row, "spec_depth"),
    spec_height: readProductField(row, "spec_height"),
  }));
  return rows.length ? rows : [{ spec_width: "", spec_depth: "", spec_height: "" }];
}

export function collectProducts(root: Element): DraftItem[] {
  const readAttachments = ask<AttachmentReader>('FomsWizardAttachments')?.readAttachments;
  return [...root.querySelectorAll("[data-product-index]")].map((card) => ({
    product_name: readProductField(card, "product_name"),
    spec_rows: collectSpecRows(card),
    internal: readProductField(card, "internal"),
    color: readProductField(card, "color"),
    option_detail: readProductField(card, "option_detail"),
    handle: readProductField(card, "handle"),
    misc: readProductField(card, "misc"),
    price: readProductField(card, "price"),
    measurement_date: readProductField(card, "measurement_date"),
    construction_date: readProductField(card, "construction_date"),
    extra_input: readProductField(card, "extra_input"),
    attachments: readAttachments ? readAttachments(card) : [],
  }));
}
