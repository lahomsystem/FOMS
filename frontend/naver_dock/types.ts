/** 서버가 `#naver-origin-data` 에 실어 보내는 값의 모양. */

/** 원본의 값 하나. `target` 이 있으면 그 칸에 넣고, 없으면 복사만 한다. */
export interface Chip {
  value: string;
  target: string;
}

/** 네이버 상품주문 하나. */
export interface Row {
  link_id: number | string;
  role: 'main' | 'addon';
  external_id?: string;
  external_order_no?: string;
  product_name?: string;
  option_text?: string;
  quantity?: number;
  amount?: number | null;
  checked?: boolean;
  reviewed?: boolean;
  /** 다시 결제하면서 취소된 옛 주문의 줄. */
  superseded?: boolean;
  /** 사람이 고른 본품. */
  assigned_main?: string | null;
  /** 서버가 짐작한 본품과 그 까닭. */
  guess_main?: string | null;
  guess_reason?: string;
  copy_chips?: ({ value?: unknown; target?: string } | null)[];
  copies?: unknown[];
  width_unit_mm?: number | null;
  width_label?: string;
  width_axes?: Record<string, string>;
}

export interface Main {
  external_id: string;
  label: string;
  /** 이름이 같은 본품이 둘일 때 구별하는 꼬리표. */
  qualifier?: string;
}

/** 네이버 주문번호 하나와 이 주문의 관계. */
export interface Household {
  order_no: string;
  label?: string;
  superseded?: boolean;
  note?: string;
}

export interface WidthHint {
  total_mm: number;
  formula: string;
  parts?: { label: string; unit_mm: number; quantity: number }[];
  mismatch?: string[];
}

export interface PaymentSum {
  count: number;
  total: number;
}

export interface Payload {
  rows?: Row[];
  mains?: Main[];
  households?: Household[];
  order_no?: string;
  order_nos?: string[];
  workbench_url?: string;
  workbench_order_no?: string;
  assign_common?: string;
  recipient_name?: string;
  recipient_tel2?: string;
  orderer_name?: string;
  orderer_differs?: boolean;
  shipping_memo?: string;
  claim_label?: string;
  claim_money_back?: boolean;
  paid_at?: string;
  pay_means?: string;
  discount?: number;
  coupon_count?: number;
  coupon_discount?: number;
  coupon_seller_burden?: number;
  extra_payment_count?: number;
  extra_payment_total?: number;
  extra_payment_by_relation?: Partial<Record<'addon' | 'repay', Partial<PaymentSum>>>;
  width_hints?: Record<string, WidthHint>;
  deposit_hint?: { relation_label?: string; live_total_display?: string } | null;
  coupon_view?: CouponView | null;
}

/** 쿠폰 내역. 낱말과 돈 글씨는 서버가 만든다. */
export interface CouponView {
  tone: string;
  line: string;
  title?: string;
  rows?: { label: string; amount: string; who: string }[];
  note?: string;
  total?: string;
  ours?: string;
}
