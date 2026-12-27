/** 견적 계산기가 주고받는 값의 모양. 칸 이름은 이미 저장된 견적과 같아야 옛 견적을 그대로 연다. */

/** 옛 견적에는 숫자 칸에 글이나 빈 값이 들어 있기도 하다. */
export type Amount = number | string | null | undefined;
export type Id = number | string;

/** 단가표의 제품. `1m` 는 미터 단가, `30cm` 는 30cm 와 1cm 단가를 함께 쓴다. */
export interface UnitPrices {
  pricing_type?: string | null;
  price_1m?: Amount;
  price_30cm?: Amount;
  price_1cm?: Amount;
}

export interface Product extends UnitPrices {
  id: Id;
  name: string;
  category?: string | null;
}

export interface AdditionalFee {
  name?: string | null;
  amount?: Amount;
}

/** 견적 한 개를 이루는 구성품. `select` 는 고른 제품, `manual` 은 직접 적은 단가, `direct` 는 추가금만 있는 줄이다. */
export interface BaseComponent {
  mode?: string;
  productId?: Id | null;
  /** 아주 오래된 견적이 쓰던 칸 이름. */
  product_id?: Id | null;
  widthMm?: Amount;
  /** 직원이 적은 그대로의 가로 글(`1200+800`). */
  widthInput?: string | null;
  additionalFees?: AdditionalFee[] | null;
  manualPricing?: UnitPrices | null;
  manualName?: string | null;
}

export interface OptionRow {
  name?: string | null;
  price?: Amount;
  quantity?: Amount;
}

/** 셈을 마친 옵션 줄. */
export interface PricedOption {
  name: string;
  price: number;
  quantity: number;
}

/** 견적 한 개. */
export interface EstimateItem {
  id?: Id;
  productId?: Id | null;
  /** 아주 오래된 견적이 쓰던 칸 이름. */
  product_id?: Id | null;
  productName?: string;
  /** 아주 오래된 견적은 제품을 통째로 담았다. */
  product?: { name?: string } | null;
  displayName?: string;
  widthMm?: Amount;
  basePrice?: Amount;
  options?: OptionRow[];
  additionalPrice?: Amount;
  totalPrice?: Amount;
  baseComponents?: BaseComponent[] | null;
  notes?: unknown;
}

/** 서버에 저장하는 견적 묶음. */
export interface EstimateData {
  estimates: EstimateItem[];
  totalBasePrice?: number;
  totalAdditionalPrice?: number;
  totalPrice?: number;
  coupon_discount?: number;
  shipping_cost?: number;
  shipping_included?: boolean | null;
  notes?: unknown;
  order_id?: Id;
}

export interface SavedEstimate {
  id?: Id;
  customer_name?: string | null;
  created_at?: string | null;
  estimate_data?: EstimateData | null;
}
