/** 지금 보고 있는 주문의 네이버 원본. */

import type { Household, Main, Payload, PaymentSum, Row, WidthHint } from './types';

export interface Dock {
  orderNos: string[];
  /** '워크벤치에서 열기'가 여는 주문. */
  workbenchOrderNo: string;
  workbenchUrl: string;
  households: Household[];
  rows: Row[];
  mains: Main[];
  assignCommon: string;
  recipientName: string;
  recipientTel2: string;
  ordererName: string;
  ordererDiffers: boolean;
  shippingMemo: string;
  claimLabel: string;
  /** 돈을 돌려주는 취소 · 반품인가. 거부된 반품은 아니다. */
  claimMoneyBack: boolean;
  paidAt: string;
  payMeans: string;
  /** 상품 할인과 쿠폰을 더한 값. */
  discount: number;
  couponCount: number;
  couponDiscount: number;
  couponSellerBurden: number;
  extraPaymentCount: number;
  extraPaymentAddon: PaymentSum;
  extraPaymentRepay: PaymentSum;
  widthHints: Record<string, WidthHint>;
  depositHint: Payload['deposit_hint'];
}

/** 화면에 그린 원본. 네이버 주문이 아니면 비어 있다. */
export const shown: { dock: Dock | null } = { dock: null };

/** 주문 폼의 자료는 폼 스크립트가 읽고 지우므로 따로 실린 것을 읽는다. */
export function readBootstrap(): Payload | null {
  const node = document.getElementById('naver-origin-data');
  if (!node) return null;
  try {
    return JSON.parse(node.textContent || 'null') as Payload | null;
  } catch (error) {
    console.error('네이버 원본을 읽지 못했습니다.', error);
    return null;
  }
}

/** 관계별로 나눈 값이 없는 답이면 합계를 모두 추가결제로 본다. */
function extraPaymentBucket(payload: Payload, key: 'addon' | 'repay'): PaymentSum {
  const split = payload.extra_payment_by_relation?.[key];
  if (split) return { count: split.count || 0, total: split.total || 0 };
  if (key === 'repay') return { count: 0, total: 0 };
  return { count: payload.extra_payment_count || 0, total: payload.extra_payment_total || 0 };
}

function payments(payload: Payload) {
  return {
    paidAt: payload.paid_at || '',
    payMeans: payload.pay_means || '',
    discount: payload.discount || 0,
    couponCount: payload.coupon_count || 0,
    couponDiscount: payload.coupon_discount || 0,
    couponSellerBurden: payload.coupon_seller_burden || 0,
    extraPaymentCount: payload.extra_payment_count || 0,
    extraPaymentAddon: extraPaymentBucket(payload, 'addon'),
    extraPaymentRepay: extraPaymentBucket(payload, 'repay'),
    depositHint: payload.deposit_hint || null,
  };
}

function people(payload: Payload) {
  return {
    recipientName: payload.recipient_name || '',
    recipientTel2: payload.recipient_tel2 || '',
    ordererName: payload.orderer_name || '',
    ordererDiffers: !!payload.orderer_differs,
    shippingMemo: payload.shipping_memo || '',
    claimLabel: payload.claim_label || '',
    claimMoneyBack: payload.claim_money_back === true,
  };
}

/** 보여 줄 줄이 없으면 null 이다. */
export function dockOf(payload: Payload | null): Dock | null {
  if (!payload?.rows?.length) return null;
  return {
    ...people(payload),
    ...payments(payload),
    orderNos: payload.order_nos || (payload.order_no ? [payload.order_no] : []),
    workbenchOrderNo: payload.workbench_order_no || '',
    workbenchUrl: payload.workbench_url || '',
    households: payload.households || [],
    rows: payload.rows,
    mains: payload.mains || [],
    assignCommon: payload.assign_common || 'COMMON',
    widthHints: payload.width_hints || {},
  };
}

/** 추가 상품이 딸린 본품. 사람이 고른 것이 먼저고, 없으면 서버가 짐작한 것이다. */
export function effectiveMain(row: Row): string | null {
  return row.assigned_main || row.guess_main || null;
}

export function householdFact(dock: Dock, orderNo: string | null | undefined): Household | null {
  return dock.households.find((house) => house.order_no === orderNo) ?? null;
}

/**
 * 반영했는지 세는 줄. 다시 결제하면서 취소된 옛 주문의 줄은 확인할 까닭이 없어 뺀다.
 * 모두 옛 주문이면 그대로 다 센다. 셀 줄이 없으면 아무도 보지 않았는데 '확인 완료'가 된다.
 */
export function liveRows(dock: Dock): Row[] {
  const live = dock.rows.filter((row) => !row.superseded);
  return live.length ? live : dock.rows;
}

/** 본품을 아직 정하지 못한 추가 상품. */
export function blockers(dock: Dock): Row[] {
  return liveRows(dock).filter((row) => row.role === 'addon' && !effectiveMain(row));
}

export function checkedCount(dock: Dock): number {
  return liveRows(dock).filter((row) => row.checked).length;
}

export function allReviewed(dock: Dock): boolean {
  return liveRows(dock).every((row) => row.reviewed);
}

export function findRow(dock: Dock, linkId: string | null): Row | undefined {
  return dock.rows.find((row) => String(row.link_id) === String(linkId));
}
