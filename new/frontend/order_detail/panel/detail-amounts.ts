/** 상세의 출고가 · 예약금 · 잔금. 제품마다 되풀이하지 않고 주문에 한 번만 보인다. */
import type { Html } from '../../shell/html';
import type { Money, OrderData, OrderItem } from './detail-types';
import type { OrderId } from './types';
import { htmlAsWritten } from './html-as-written';

export const amountHtml = (orderId: OrderId): Html => htmlAsWritten`
                  <div class="d-flex flex-column align-items-end gap-2 mt-3 erp-amount-block">
                    <div class="d-flex justify-content-between justify-content-md-end align-items-center gap-2 w-100 od-amount-row">
                      <span class="fw-bold text-nowrap">출고가</span>
                      <div class="badge bg-primary text-end erp-amount-value" id="erp-items-total-${orderId}">0원</div>
                    </div>
                    <div class="d-flex justify-content-between justify-content-md-end align-items-center gap-2 w-100 od-amount-row">
                      <label for="erp-deposit-amount-${orderId}" class="form-label mb-0 fw-bold text-nowrap">예약금(선금)</label>
                      <input type="text" id="erp-deposit-amount-${orderId}" inputmode="numeric" placeholder="0원" maxlength="24" readonly class="erp-amount-value erp-amount-value--deposit">
                    </div>
                    <div id="erp-remaining-section-${orderId}" class="d-none justify-content-between justify-content-md-end align-items-center gap-2 w-100 od-amount-row">
                      <label class="form-label mb-0 fw-bold text-nowrap">잔금</label>
                      <div class="erp-amount-value erp-amount-value--balance text-end" id="erp-remaining-amount-${orderId}">0원</div>
                    </div>
                  </div>`;

/** 저장된 꼴이 무엇이든 원 단위 숫자로 읽는다. 못 읽으면 0 이다. */
function coerceAmount(value: unknown): number {
  if (value === null || value === undefined) return 0;
  if (typeof value === 'object') {
    const { amount, raw } = value as Money;
    return coerceAmount(amount || raw || 0);
  }
  if (typeof value === 'number') return Number.isFinite(value) && value > 0 ? Math.round(value) : 0;
  const digits = String(value || '').replace(/[^0-9]/g, '');
  return digits ? parseInt(digits, 10) : 0;
}

/** 읽히는 첫 금액. 모두 0 이면 0 이다. */
const firstAmount = (...values: unknown[]): number => values.map(coerceAmount).find(Boolean) ?? 0;

/** '배송비: 30,000' 처럼 줄마다 적은 금액을 더한다. */
function sumFreeInputFromText(text: unknown): number {
  const lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
  return lines.reduce((sum, one) => {
    const trimmed = one.trim();
    const afterColon = /^[^:：]+[:：]\s*(.+)$/.exec(trimmed)?.[1];
    return sum + coerceAmount((afterColon ?? trimmed).trim());
  }, 0);
}

function freeInputAmount(sd: OrderData): number {
  const kept = sd.payments?.free_input;
  return firstAmount(sd.totals?.free_input_amount) || sumFreeInputFromText(sd.payment?.free_input || kept?.value || kept?.raw);
}

function amountsOf(sd: OrderData, items: OrderItem[]) {
  const totals = sd.totals || {};
  const itemsTotal = coerceAmount(totals.items_total) || items.reduce((sum, item) => sum + coerceAmount(item.price), 0);
  const deposit = firstAmount(sd.payment?.deposit, sd.payments?.deposit, totals.deposit_amount);
  const discount = firstAmount(sd.payment?.discount, totals.discount_amount);
  const beforeDiscount = itemsTotal + freeInputAmount(sd);
  return {
    itemsTotal,
    deposit,
    // 할인은 출고가에서 이미 뺐으므로 따로 보이지 않는다.
    shipping: coerceAmount(totals.shipping_price) || Math.max(0, beforeDiscount - discount),
    remaining: firstAmount(totals.final_amount, totals.balance_amount) || Math.max(0, beforeDiscount - deposit - discount),
  };
}

const won = (n: number): string => (n > 0 ? n.toLocaleString('ko-KR') + '원' : '0원');

export function fillAmounts(orderId: OrderId, sd: OrderData, items: OrderItem[]): void {
  const { itemsTotal, deposit, shipping, remaining } = amountsOf(sd, items);
  const write = (id: string, text: string): void => {
    const el = document.getElementById(`${id}-${orderId}`);
    if (el) el.textContent = text;
  };
  write('erp-items-total', won(shipping));
  write('erp-remaining-amount', won(remaining));
  const depositEl = document.getElementById(`erp-deposit-amount-${orderId}`) as HTMLInputElement | null;
  if (depositEl) depositEl.value = deposit > 0 ? won(deposit) : '';
  const section = document.getElementById(`erp-remaining-section-${orderId}`);
  section?.classList.toggle('d-flex', itemsTotal > 0);
  section?.classList.toggle('d-none', !(itemsTotal > 0));
}
