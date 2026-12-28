/** 견적에서 뺄 '이미 낸 돈'을 서버의 답이나 화면에서 읽는다. */

export interface OrderPayment {
  amount?: unknown;
  payment_amount?: unknown;
  deposit_amount?: unknown;
  raw?: unknown;
  label?: string;
}

export interface PaidAmount { amount: number; label: string }

export function formatNumber(num: number): string {
  return Math.round(num).toLocaleString('ko-KR');
}

/** 숫자만 남겨 읽는다. 객체로 오면 그 안의 금액을 찾는다. */
function readAmount(value: unknown): number {
  if (value === null || value === undefined) return 0;
  if (typeof value === 'object') {
    const inner = value as OrderPayment;
    return readAmount(inner.amount || inner.payment_amount || inner.deposit_amount || inner.raw);
  }
  const digits = String(value).replace(/[^0-9]/g, '');
  return digits ? parseInt(digits, 10) : 0;
}

/** 서버의 답에 금액이 없으면 예전 주문서의 카드에 적힌 결제금액을 쓴다. */
export function resolvePayment(given: unknown): PaidAmount {
  const payload: OrderPayment = given && typeof given === 'object' ? given : {};
  const onCard = document.querySelector<HTMLElement>('.card[data-order-id]')?.dataset.paymentAmount;
  const plain = typeof given === 'object' ? null : given;
  const amount = [payload.amount, payload.payment_amount, payload.deposit_amount, plain, onCard]
    .map(readAmount).find((one) => one > 0) ?? 0;
  const usual = readAmount(payload.deposit_amount) > 0 ? '예약금(선금)' : '선 결제 금액';
  return { amount, label: payload.label || usual };
}
