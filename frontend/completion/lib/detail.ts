/** PC 자세히 칸과 크게 보기 창 옆 칸이 함께 쓰는 조각. */
import { html, type Html } from './html';

export function orderPageUrl(orderId: number): string {
  return `/edit/${orderId}?open=erp-order`;
}

export function detailTop(chip: Html, name: string | null | undefined, number: string, orderId: number): Html {
  return html`<div class="foms-cmp-detail__top">${chip}<h2>${name}</h2>
    <span class="foms-cmp-detail__no">${number}</span>
    <a class="foms-cmp-detail__open" href="${orderPageUrl(orderId)}">주문 자세히 열기</a>
  </div>`;
}

export function factRows(facts: readonly (readonly [label: string, value: string])[]): Html[] {
  return facts.map(([label, value]) => html`<div><dt>${label}</dt><dd>${value}</dd></div>`);
}

export function memoBox(title: string, body: string | null | undefined, noneText: string): Html {
  const text = String(body || '').trim();
  return html`<div class="foms-cmp-memo">
    <div class="foms-cmp-memo__title">${title}</div>
    <div class="foms-cmp-memo__body${text ? '' : ' is-none'}">${text || noneText}</div>
  </div>`;
}

export function settlementButton(orderId: number, extraClass = ''): Html {
  return html`<button type="button" class="foms-cmp-btn${extraClass}" data-action="open-settlement-modal"
    data-order-id="${orderId}">비용 청구</button>`;
}
