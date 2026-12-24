/** 재시공 묶음. 완전히 끝난 집이 아니므로 완료와 따로 보여 준다. */
import { numberedRow, remakeCard } from './cards';
import { html, NOTHING, type Html } from '../shell/html';
import { remakeOrders } from './lib/lists';
import { firstWorker } from './lib/orders';
import { emptyNote, sectionHead } from './lib/parts';
import { state } from './lib/state';
import { joinDots } from './lib/text';
import type { Order } from './lib/types';

export function remakeChip({ remake }: Order): Html {
  return html`<span class="foms-cmp-chip is-remake">재시공 · ${remake?.label}</span>`;
}

export function remakeWhen({ remake }: Order): string {
  return remake?.visit_label ? `${remake.visit_label} 재방문` : '재방문 날짜 미정';
}

function managerRow(order: Order): Html {
  const sub = joinDots([remakeWhen(order), firstWorker(order), order.remake?.items_text]);
  return numberedRow(order, sub, remakeChip(order));
}

/** 관리자 폰: AS 묶음 바로 위에 늘 보인다. */
export function managerRemakeSection(): Html {
  const orders = remakeOrders();
  return html`
    ${sectionHead('재시공 진행 중', `${orders.length}건`, 'is-gap')}
    ${orders.length ? html`<div class="foms-cmp-list is-remake-top is-boss">${orders.map(managerRow)}</div>` : noRemake()}`;
}

/** 시공 기사 · 영업 폰: [재시공] 탭, 그리고 재시공이 있을 때만 첫 탭 아래. */
export function remakeSection(): Html {
  const orders = remakeOrders();
  const isOwnTab = state.tab === 'remake';
  const isFirstTab = state.tab === (state.view === 'sales' ? 'week' : 'today');
  if (!isOwnTab && !(isFirstTab && orders.length)) return NOTHING;
  return html`
    ${sectionHead('재시공 진행 중', `${orders.length}건`, isOwnTab ? 'is-first' : 'is-gap')}
    ${orders.length ? orders.map((order) => remakeCard(order, remakeWhen(order), remakeChip(order))) : noRemake()}`;
}

function noRemake(): Html {
  return emptyNote('진행 중인 재시공이 없습니다');
}
