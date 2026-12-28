/** 주문을 불러와 양식을 연다. */
import {
  confirmationsOf,
  deepClone,
  resolveBalanceNote,
  resolveCashReceipt,
  resolveDepositAmount,
  resolveDiscountAmount,
  freeInputRest,
  resolveFreeInputText,
  splitFreeInputForForm,
} from './amounts';
import { ordererSelectOptions } from './choices';
import { setCompleteVisible } from './complete';
import type { Amounts, CardContext, OpenOrder, OrderDoc, TopFields } from './model';
import { flushPending, hasUnsavedConflict } from './save';
import { publishAlimtalkTrace } from './send';
import { hasLeft, hideAutosaveBadge, injectEl, renderTopbarId, setState, setStatus, state, structuredUrl } from './state';
import { renderActiveTab } from './tabs';

/** 서버가 주는 주문. `structured_data` 밖의 칸은 주문표에 따로 있는 값이다. */
interface OrderReply extends Partial<TopFields> {
  success?: boolean;
  structured_data?: OrderDoc | null;
  notes?: string | null;
  structured_schema_version?: number | null;
  structured_confidence?: unknown;
  mutation_version?: unknown;
  can_toggle_order_flags?: boolean;
  can_toggle_factory2_flag?: boolean;
}

export function topFieldsOf(data: OrderReply): TopFields {
  return {
    received_date: data.received_date || "",
    received_time: data.received_time || "",
    is_self_measurement: !!data.is_self_measurement,
    is_regional: !!data.is_regional,
    construction_type: data.construction_type || "",
  };
}

function amountsOf(sd: OrderDoc): Amounts {
  const freeParts = splitFreeInputForForm(resolveFreeInputText(sd));
  return {
    deposit: resolveDepositAmount(sd),
    discount: resolveDiscountAmount(sd),
    freeText: freeParts.text,
    freeAmount: freeParts.amount,
    freeRest: freeInputRest(resolveFreeInputText(sd)),
    cashReceipt: resolveCashReceipt(sd),
    balanceNote: resolveBalanceNote(sd),
  };
}

/** 발주사가 보기에 없는 이름인가. 그렇다면 직접 입력 칸을 연다. */
function hasUnlistedOrderer(sd: OrderDoc): boolean {
  const name = String((sd.parties && sd.parties.orderer && sd.parties.orderer.name) || "").trim();
  return name !== "" && !ordererSelectOptions().some(function (o) { return o[0] === name; });
}

function openOrder(orderId: string, ctx: CardContext | null | undefined, data: OrderReply, sd: OrderDoc): OpenOrder {
  return {
    orderId: orderId,
    ctx: ctx || {},
    structured: sd,
    notes: data.notes || "",
    schemaVersion: data.structured_schema_version || 1,
    confidence: data.structured_confidence != null ? data.structured_confidence : null,
    mutationVersion: typeof data.mutation_version === "number" ? data.mutation_version : null,
    conflict: false,
    // 서버가 정한 대로 따른다. 값이 없으면 고칠 수 있다고 본다. 진짜로 막는 곳은 서버다.
    canToggleFlags: data.can_toggle_order_flags !== false,
    canToggleFactory2: data.can_toggle_factory2_flag !== false,
    topBaseline: topFieldsOf(data),
    top: topFieldsOf(data),
    amounts: amountsOf(sd),
    paymentBase: confirmationsOf(sd.payment && typeof sd.payment === "object" ? sd.payment : {}),
    ordererDirect: hasUnlistedOrderer(sd),
    activeItem: 0,
    activeTab: "order",
    convText: "", // [변환 텍스트 생성]을 누르기 전까지 비어 있다.
    photos: [],
    saving: false,
    pendingSave: false,
    dirty: false,
    saveTimer: null,
  };
}

/** 저장하지 못한 입력이 남아 있으면 다른 주문으로 옮겨도 되는지 묻는다. */
function mayLeaveFor(orderId: string): boolean {
  if (!state || state.orderId === orderId || !hasUnsavedConflict()) return true;
  return window.confirm("저장하지 못한 입력이 있습니다. 다른 주문으로 옮기면 입력한 내용이 사라집니다. 옮길까요?");
}

function clearForm(inj: HTMLElement | null): void {
  if (inj) {
    inj.innerHTML = '<div class="foms-tmf__loading">주문 원장 불러오는 중…</div>';
  }
  setStatus("", "");
  hideAutosaveBadge();
  // 앞 주문의 완료 단추가 남지 않게, 새 주문의 단계를 알 때까지 숨긴다.
  setCompleteVisible(false);
}

function showLoadFailure(inj: HTMLElement | null): void {
  if (inj) inj.innerHTML = '<div class="foms-tmf__loading">주문 원장을 불러오지 못했습니다.</div>';
}

/** 다 그린 뒤에 끝난다. 실측을 끝낸 다음 새 단계로 다시 그릴 때도 쓴다. */
export function load(orderId: string, ctx?: CardContext | null): Promise<void> {
  if (!mayLeaveFor(orderId)) return Promise.resolve();
  // 앞 주문에서 아직 저장하지 않은 것을 먼저 저장한다.
  flushPending();

  const inj = injectEl();
  clearForm(inj);

  return fetch(structuredUrl(orderId), { credentials: "same-origin" })
    .then(function (res) {
      return res.json();
    })
    .then(function (data: OrderReply | null) {
      if (hasLeft()) return;
      if (!data || !data.success) {
        showLoadFailure(inj);
        return;
      }
      const sd = deepClone(data.structured_data);
      setState(openOrder(orderId, ctx, data, sd));
      renderTopbarId();
      renderActiveTab();
      publishAlimtalkTrace(sd.alimtalk_measurement || null);
    })
    .catch(function () {
      showLoadFailure(inj);
    });
}
