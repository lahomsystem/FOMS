/** 주문서의 값을 저장할 꼴로 모은다. */
import { erpCoerceAmount } from '../shared/amounts';
import { ERP_PRESERVED_TOP_LEVEL_KEYS, erpCollectStructured } from '../shared/collect';
import type { OrderFormData } from '../shared/fill';
import { erpGetDraftRequestToken, erpIsDraftBackedOrder } from '../shared/order-id';
import { erpGetRegionalConstructionType } from '../shared/orderer';
import type { AmountValue, OrderDocument, OrderItem } from '../shared/types';

/** 저절로 저장하는 양식 하나. draft_token 은 화면을 열 때마다 새로 짓는 표식이다. */
export interface FormPayload extends OrderFormData {
  draft_token: string;
}

type SomeText = string | number | null | undefined | { value?: SomeText; raw?: SomeText; text?: SomeText };

/**
 * 저장된 주문에서 사람이 이 폼으로 고치고 [저장]해야 남는 것만 추린다. 폼을 읽을 때 딸려 오는 나머지까지 견주면 열어
 * 보기만 하거나 푸시만 보내도 '고친 것'이 된다. 빼는 것:
 *  - 화면 사본에서 그대로 옮겨 싣는 키(AS 기록 …). 그 가운데 사람이 고치는 시공 담당자와 견적서 손줄은 남긴다.
 *  - 단계 말고 workflow 에 딸린 기록
 *  - 입금 확인 · 잔금 결제수단: 누르는 순간 서버에 저장된다. 초안은 [저장]해야 남으니 그대로 둔다.
 *  - 품목마다 붙는 단가 묶음(pricing): 제품명 · 규격 · 옵션 · 금액 칸에서 계산한 값이라 고치면 그 칸에서 드러난다.
 *    읽을 때마다 시각(computed_at)이 새로 찍히고, 제품 목록이 늦게 오면 나중에 붙는다.
 */
function editedParts(sd: OrderDocument): Record<string, unknown> {
  const parts: Record<string, unknown> = { ...sd };
  for (const key of ERP_PRESERVED_TOP_LEVEL_KEYS) delete parts[key];
  parts.workers = sd.shipment?.construction_workers;
  parts.workflow = sd.workflow?.stage;
  // 손줄은 값만 정한 차례로 견준다 — 서버를 다녀오면 칸 차례가 바뀌고, 견적서 탭은 열기만 해도 빈 목록을 만든다.
  parts.estimate_rows = hasEstimatePreviewContent(sd) ? sd.estimate_preview?.manual_rows?.map((row) => [
    row.after_index, row.product_name, row.spec, row.color, row.quantity, row.amount, row.affects_total === true,
  ]) : undefined;
  if (!erpIsDraftBackedOrder()) {
    parts.payment = Object.fromEntries(
      Object.entries(sd.payment || {}).filter(([key]) => !/_confirmed|^balance_method/.test(key)),
    );
  }
  parts.items = (sd.items || []).map((item) => ({ ...item, pricing: undefined }));
  return parts;
}

/** 폼이 바뀌었는지 견줄 때 쓰는 글. 화면을 열 때마다 새로 짓는 표식(draft_token)은 뺀다. */
export function editCompareJson(payload: FormPayload): string {
  const sd = payload && payload.structured_data;
  return JSON.stringify({ ...payload, draft_token: undefined, structured_data: sd ? editedParts(sd) : sd });
}

/** 단가 묶음이 붙은 품목이 있나 — 제품 이름이 계산기 제품 목록에 있는 주문이다. */
export function hasItemPricing(payload: FormPayload): boolean {
  const items: (OrderItem & { pricing?: unknown })[] | null | undefined = payload?.structured_data?.items;
  return Array.isArray(items) && items.some((item) => !!item?.pricing);
}

export function draftToken(): string {
  return erpGetDraftRequestToken();
}

function getVal(id: string): string {
  const el = document.querySelector<HTMLInputElement>(`#${id}`);
  return el ? el.value || '' : '';
}

function getCheck(id: string): boolean {
  return !!document.querySelector<HTMLInputElement>(`#${id}`)?.checked;
}

function constructionType(): string {
  return erpGetRegionalConstructionType();
}

/** 지금 폼을 저절로 저장할 꼴로 읽는다. */
export function collectPayload(): FormPayload {
  let structured: OrderDocument | null = null;
  try {
    structured = erpCollectStructured();
  } catch (e) {
    // 폼을 다 못 읽어도 나머지 칸은 저장한다.
  }
  return {
    draft_token: draftToken(),
    structured_data: structured,
    received_date: getVal('erp-received-date'),
    received_time: getVal('erp-received-time'),
    notes: getVal('erp-notes'),
    is_self_measurement: getCheck('erp-self-measurement'),
    is_regional: getCheck('erp-regional-order'),
    construction_type: constructionType(),
    // 협력사 지방주문의 상차일도 바뀌면 고친 것이고, 이어쓸 때 함께 되살린다.
    shipping_scheduled_date: getVal('erp-partner-load-date'),
  };
}

function hasAmount(value: AmountValue): boolean {
  return erpCoerceAmount(value) > 0;
}

function autosaveTextValue(value: SomeText): string {
  if (value == null) return '';
  if (typeof value === 'object') return autosaveTextValue(value.value || value.raw || value.text || '');
  return String(value || '').trim();
}

/** 묶음이 아니면(비었거나 글자면) 빈 묶음으로 본다. */
function group<T extends object>(value: T | null | undefined): Partial<T> {
  return value && typeof value === 'object' ? value : {};
}

function hasPaymentContent(sd: OrderDocument): boolean {
  const payment = group(sd.payment);
  const legacy = group(sd.payments);
  const totals = group(sd.totals);
  return hasAmount(payment.deposit || legacy.deposit || totals.deposit_amount)
    || hasAmount(payment.discount || totals.discount_amount)
    || [payment.free_input || legacy.free_input, payment.cash_receipt || legacy.cash_receipt, payment.balance_note]
      .some((one) => !!autosaveTextValue(one));
}

/** 줄마다 이 칸들을 보아 하나라도 적혀 있나. */
function anyFilled<K extends string>(rows: (Partial<Record<K, unknown>> | null)[], keys: K[]): boolean {
  return rows.some((row) => keys.some((key) => !!String(row?.[key] || '').trim()));
}

function hasEstimatePreviewContent(sd: OrderDocument): boolean {
  const rows = group(sd.estimate_preview).manual_rows;
  return Array.isArray(rows) && anyFilled(rows, ['product_name', 'spec', 'color', 'quantity', 'amount']);
}

/** 새 주문서에 처음부터 들어 있는 값(standard)이 아니라 사람이 적은 글인가. */
function isTyped(value: string | null | undefined, standard: string): boolean {
  const text = (value || '').trim();
  return !!text && text !== standard;
}

/** 사람이 쓴 것이 있나. 있어야 서버에 초안을 만든다(서버도 같은 기준으로 본다). */
export function hasMeaningfulContent(payload: FormPayload): boolean {
  if ((payload.notes || '').trim()) return true;
  const sd = payload.structured_data;
  if (!sd || typeof sd !== 'object') return false;
  if (hasPaymentContent(sd) || hasEstimatePreviewContent(sd)) return true;
  const customer = sd.parties?.customer;
  if (isTyped(customer?.name, 'ERP Order')) return true;
  if (isTyped(customer?.phone, '000-0000-0000')) return true; // noqa: FOMS1 — 회사 전화가 아니라 빈 전화 칸에 넣던 값이다
  if (isTyped(sd.site?.address_full || sd.site?.address_main, '-')) return true;
  // 색 · 손잡이 · 옵션 칸에는 처음부터 "상담"이 들어 있어 보지 않는다. 보면 빈 양식이 쓰던 초안을 덮는다.
  return anyFilled(sd.items || [], ['product_name', 'spec', 'price']);
}

/** 두 값이 같은가. 품목의 단가 묶음(pricing)은 읽을 때마다 시각이 새로 찍혀서 빼고 본다. */
function sameValue(a: unknown, b: unknown): boolean {
  const plain = (value: unknown): string => JSON.stringify(value, (key, one) => (key === 'pricing' ? undefined : one));
  return plain(a) === plain(b);
}

function isGroup(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}

/** 답을 기다리는 글(mine)에서 쓰던 사람이 안 건드린 칸(before 와 같은 칸)을 방금 저장한 값(saved)으로 바꾼다. 둘 다 고친 칸은 clashes 에 담는다. */
export function takeSavedCells(mine: unknown, before: unknown, saved: unknown, clashes: unknown[]): unknown {
  if (sameValue(mine, before)) return saved;
  if (!isGroup(mine) || !isGroup(before) || !isGroup(saved)) {
    if (!sameValue(saved, before) && !sameValue(saved, mine)) clashes.push(mine);
    return mine;
  }
  const out: Record<string, unknown> = {};
  for (const key of Object.keys({ ...saved, ...mine })) {
    out[key] = takeSavedCells(mine[key], before[key], saved[key], clashes);
  }
  return out;
}
