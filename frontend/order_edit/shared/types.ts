/** 주문서의 여러 파일이 함께 쓰는 형. 저장된 주문에서 실제로 읽는 칸만 적는다. */

/** 금액 칸. 숫자나 '1,000원' 같은 글이고, 옛 주문은 `{ amount, raw }` 로 들어 있다. */
export type AmountValue = number | string | null | undefined | { amount?: AmountValue; raw?: AmountValue };

/** 글 칸. 옛 주문은 `{ value, raw }` 로 들어 있다. */
export type TextValue = string | number | null | undefined | { value?: string | number | null; raw?: string | number | null };

/** 참 · 거짓 칸. 옛 주문은 숫자나 'true' 같은 글로 들어 있다. */
export type FlagValue = boolean | number | string | null | undefined;

/** 이름 하나. 옛 주문은 `{ name }` · `{ text }` · `{ value }` 가운데 하나로 들어 있다. */
export type WorkerEntry = string | null | undefined | { name?: string | null; text?: string | null; value?: string | null };

/** 이름 여럿. 쉼표나 줄바꿈으로 이은 글이거나 목록이다. */
export type WorkerNames = string | WorkerEntry[] | null | undefined;

export interface DiscountLine {
  label?: string;
  amount?: AmountValue;
}

/** 추가 항목 묶음(`frontend/order_extras`)이 내놓는 것. 첫 줄은 주문서의 자유 입력 칸이고 둘째 줄부터 맡는다. */
export interface ExtraItems {
  fill(stored: string): void;
  text(): string;
  total(): number;
}

export type PaymentKind = 'deposit' | 'balance';

/** 주문에 저장된 결제 칸. */
export interface SavedPayment {
  deposit?: AmountValue;
  discount?: AmountValue;
  discounts?: DiscountLine[] | null;
  free_input?: string | number | null;
  cash_receipt?: string | null;
  balance_note?: string | null;
  deposit_confirmed?: FlagValue;
  deposit_confirmed_at?: string | null;
  deposit_confirmed_by?: string | null;
  deposit_confirmed_by_user_id?: number | null;
  balance_confirmed?: FlagValue;
  balance_confirmed_at?: string | null;
  balance_confirmed_by?: string | null;
  balance_confirmed_by_user_id?: number | null;
  balance_method?: string | null;
  balance_method_text?: string | null;
}

/** `_erpNormalizePaymentData` 가 빈칸 없이 채워 준 결제 값. */
export interface OrderPayment extends SavedPayment {
  deposit: number;
  discount: number;
  discounts: DiscountLine[] | null;
  free_input: string;
  cash_receipt: string;
  balance_note: string;
  deposit_confirmed: boolean;
  deposit_confirmed_at: string | null;
  deposit_confirmed_by: string | null;
  deposit_confirmed_by_user_id: number | null;
  balance_confirmed: boolean;
  balance_confirmed_at: string | null;
  balance_confirmed_by: string | null;
  balance_confirmed_by_user_id: number | null;
  balance_method: string | null;
  balance_method_text: string | null;
}

/** 결제 칸이 따로 없던 옛 주문의 입금 칸. */
export interface OldPayments {
  deposit?: AmountValue;
  cash_receipt?: TextValue;
  free_input?: TextValue;
}

export interface OrderTotals {
  items_total: number;
  free_input_amount: number;
  contract_total: number;
  deposit_amount: number;
  discount_amount: number;
  balance_amount: number;
  final_amount: number;
  shipping_price: number;
}

export interface SpecRow {
  spec_width?: string | number | null;
  spec_depth?: string | number | null;
  spec_height?: string | number | null;
}

export interface OrderItem extends SpecRow {
  uid?: string;
  product_name?: string | null;
  spec?: string | null;
  spec_rows?: SpecRow[];
  price?: AmountValue;
  internal?: string | null;
  color?: string | null;
  option_detail?: string | null;
  handle?: string | null;
  misc?: string | null;
  extra_input?: string | null;
  measurement_date?: string | null;
  construction_date?: string | null;
  no_drawing?: FlagValue;
}

export interface OrderManager {
  name?: string | null;
  names?: WorkerEntry[] | null;
}

interface ScheduleSlot {
  date?: string | null;
  time?: string | null;
}

/** AS 를 돈 받고 하는지. */
interface AsBilling {
  type?: string | null;
  amount?: AmountValue;
}

/** 견적서에 손으로 더한 줄. */
export interface EstimateRow {
  id?: string | null;
  after_index?: number | string | null;
  product_name?: string | null;
  spec?: string | null;
  color?: string | null;
  quantity?: number | string | null;
  amount?: AmountValue;
  affects_total?: boolean;
}

/** 주문 문서(`structured_data`). */
export interface OrderDocument {
  payment?: SavedPayment | null;
  payments?: OldPayments | null;
  totals?: Partial<Record<keyof OrderTotals, AmountValue>> | null;
  parties?: {
    customer?: { name?: string | null; phone?: string | null } | null;
    orderer?: { name?: string | null } | null;
    /** 옛 주문은 이름만 글로 들어 있다. */
    manager?: OrderManager | string | null;
  } | null;
  site?: { address_full?: string | null; address_main?: string | null; address_detail?: string | null } | null;
  schedule?: { measurement?: ScheduleSlot | null; construction?: ScheduleSlot | null } | null;
  shipment?: {
    construction_workers?: WorkerNames;
    /** 품목마다 따로 정한 시공자. 열쇠는 품목의 `uid` 다. */
    item_workers?: Record<string, WorkerNames> | null;
    construction_time?: string | null;
    as_content?: string | null;
    as_billing?: AsBilling | null;
  } | null;
  workflow?: { stage?: string | null } | null;
  notes?: {
    phone_note?: string | null;
    address_note?: string | null;
    measurement_note?: string | null;
    construction_note?: string | null;
  } | null;
  flags?: { urgent?: FlagValue; urgent_reason?: string | null; factory2?: FlagValue; happy_call?: string | null } | null;
  items?: OrderItem[] | null;
  as_drawing_status?: string | null;
  drawing_current_files?: { key?: string | null }[] | null;
  estimate_preview?: { manual_rows?: EstimateRow[] | null } | null;
  meta?: { draft?: boolean; wdc_estimate_id?: number | string | null } | null;
}

export interface PaymentIcons {
  depositConfirmed?: string;
  depositUnconfirmed?: string;
  balanceConfirmed?: string;
  balanceUnconfirmed?: string;
}

/** 화면 틀과 옛 스크립트가 window 에 두고 함께 고쳐 쓰는 값. `ask` 는 처음 내놓은 값을 줄 수 있어 window 에서 바로 읽는다. */
declare global {
  interface Window {
    ORDER_ID?: number;
    ERP_ORDER_ENABLED?: FlagValue;
    USE_DIRECT_UPLOAD?: boolean;
    __ERP_DRAFT_ENDPOINT?: string;
    __ERP_DRAFT_REQUEST_TOKEN?: string;
    __ERP_ORDER_DRAFT_MODE?: boolean;
    __ERP_PAYMENT_ICON_URLS?: PaymentIcons;
    __erpDraftUnloadBound?: boolean;
    __erpLastMutationVersion?: number | null;
    __erpLastStructuredData?: OrderDocument | null;
  }
}
