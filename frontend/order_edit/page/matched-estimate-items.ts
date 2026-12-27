/** 매칭된 견적서의 제품 줄과 비고를 그린다. */
import { html, type Html, NOTHING } from '../../shell/html';
import { htmlAsWritten } from '../shared/html-as-written';
import { formatNumber } from './matched-payment';

export interface EstimateOption { name?: string; quantity?: number; price?: number }

export interface EstimateItem {
  displayName?: string;
  productName?: string;
  widthMm: number;
  totalPrice: number;
  options?: EstimateOption[];
  notes?: string;
}

/** 비고를 한 줄씩 나눠 그린다. 빈 줄은 뺀다. */
export function noteLines(notes: string): Html[] {
  return notes.split('\n').filter((line) => line.trim())
    .map((line) => html`<div class="order-match-line">${line.trim()}</div>`);
}

/** 여러 개를 고른 옵션은 합친 금액을, 하나면 더해지는 금액을 적는다. */
function optionLine(option: EstimateOption): Html {
  const quantity = option.quantity || 1;
  const price = option.price || 0;
  const name = option.name || '';
  const text = quantity > 1 ? `${name} × ${quantity} = 총${formatNumber(price * quantity)}원` : `${name}: +${formatNumber(price)}원`;
  return html`<li class="order-match-line">- ${text}</li>`;
}

function optionList(options: EstimateOption[] | undefined): Html {
  if (!options?.length) return html`<span class="text-muted">-</span>`;
  return html`<ul class="list-unstyled mb-0">${options.map(optionLine)}</ul>`;
}

function itemNotes(notes: string | undefined): Html {
  if (!notes) return NOTHING;
  return htmlAsWritten`
                                <div class="mt-2 pt-2 border-top border-dark border-opacity-25">
                                    <small class="text-dark fw-bold d-block mb-1 order-match-item-note">
                                        <i class="fas fa-sticky-note me-1 text-dark"></i>비고:
                                    </small>
                                    <div class="small">
                                        ${noteLines(notes)}
                                    </div>
                                </div>
                            `;
}

function itemRow(item: EstimateItem): Html {
  return htmlAsWritten`
                            <tr>
                                <td class="align-middle fw-bold">${item.displayName || item.productName || ''}</td>
                                <td class="align-middle">${item.displayName ? '-' : `${formatNumber(item.widthMm)}mm`}</td>
                                <td class="align-middle">
                                    ${optionList(item.options)}
                                    ${itemNotes(item.notes)}
                                </td>
                                <td class="align-middle text-end">${formatNumber(item.totalPrice)}원</td>
                            </tr>
                        `;
}

export function itemRows(items: EstimateItem[]): Html | Html[] {
  if (items.length) return items.map(itemRow);
  return html`<tr><td colspan="4" class="text-center text-muted">견적 상세 내역이 없습니다.</td></tr>`;
}
