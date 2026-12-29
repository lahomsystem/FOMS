/** PC 자세히 칸과 크게 보기 창 옆 칸이 함께 쓰는 조각. */
import { dayWithWeekday } from '../../shell/dates';
import { html, type Html } from '../../shell/html';
import { itemsText } from './orders';
import { hasNoPhoto } from './photo-groups';
import type { ViewerOrder } from './types';

type Fact = readonly [label: string, value: string | Html[]];

export function orderPageUrl(orderId: number): string {
  return `/edit/${orderId}?open=erp-order`;
}

export function detailTop(chip: Html, name: string | null | undefined, number: string, orderId: number): Html {
  return html`<div class="foms-cmp-detail__top">${chip}<h2>${name}</h2>
    <span class="foms-cmp-detail__no">${number}</span>
    <a class="foms-cmp-detail__open" href="${orderPageUrl(orderId)}">주문 자세히 열기</a>
  </div>`;
}

/** 집 하나를 알려 주는 네 줄. 놓는 차례는 부르는 쪽이 정한다. */
export function orderFacts(order: ViewerOrder, isAs: boolean): Record<'day' | 'workers' | 'sales' | 'items', Fact> {
  const workers = (isAs && order.as_workers) || order.workers || [];
  const day = isAs ? order.as_visit_date : order.construction_iso;
  return {
    day: [isAs ? 'AS 방문일' : '시공일', day ? dayWithWeekday(day) : '미정'],
    workers: isAs || !order.worker_items?.length
      ? [isAs ? 'AS 기사' : '시공 기사', workers.join(' · ') || '미정']
      : ['시공 기사', workerItems(order)],
    sales: ['영업 담당', order.manager_name || '-'],
    items: ['품목', itemsText(order) || '-'],
  };
}

/** 공동 시공한 집: 기사마다 맡은 제품을 한 줄씩. `markNoPhoto` 면 사진을 안 올린 기사에게 표시를 단다. */
export function workerItems(order: ViewerOrder, markNoPhoto = false): Html[] {
  return (order.worker_items ?? []).map(({ name, items }) => html`<span class="foms-cmp-who"><span class="foms-cmp-who__name">${name || '시공자 미정'}</span> ${items.join(' · ')}${
    markNoPhoto && hasNoPhoto(order, name) ? html` <b class="foms-cmp-who__none">사진 없음</b>` : ''}</span>`);
}

export function factRows(facts: readonly Fact[]): Html[] {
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
