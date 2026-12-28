/** 진행 중인 견적 목록 그리기. */
import { html, setHtml } from '../../shell/html';
import { isSameId } from '../base/ids';
import type { Id } from '../base/types';
import { calculateTotalEstimates } from '../money/show-total';
import { getEstimates, onProductsChange } from '../state';
import { cardBodyHtml, cardHtml } from './card';
import { summaryHtml } from './summary';

let watchingProducts = false;

/** 카드 한 장의 안쪽만 다시 그린다. 휴대폰에서는 입력 칸이 목록 안에 들어와 있어 목록을 통째로 그리면 사라진다. */
export function refreshEstimateCard(id: Id): void {
  const estimate = getEstimates().find((one) => isSameId(one.id, id));
  const cards = document.querySelectorAll<HTMLElement>('#estimatesListContainer .card[data-estimate-id]');
  const body = Array.from(cards).find((card) => card.dataset.estimateId === String(id))?.querySelector('.card-body');
  if (!estimate || !body) return;
  setHtml(body, cardBodyHtml(estimate));
  body.classList.add('quote-redrawn');
  calculateTotalEstimates();
}

/** 제품 목록이 카드보다 늦게 오면 카드의 단가 줄이 비므로, 온 뒤에 다시 채운다. */
function watchProductsOnce(): void {
  if (watchingProducts) return;
  watchingProducts = true;
  onProductsChange(() => {
    for (const { id } of getEstimates()) refreshEstimateCard(id!);
  });
}

export function renderEstimatesList(): void {
  watchProductsOnce();
  const estimates = getEstimates();
  const container = document.getElementById('estimatesListContainer')!;
  if (!estimates.length) {
    setHtml(container, html`<p class="text-muted text-center mb-0">추가된 견적이 없습니다.</p>`);
    return;
  }
  setHtml(container, html`<div class="row g-3">${estimates.map(cardHtml)}${summaryHtml(estimates.length)}</div>`);
  document.getElementById('saveEstimateBtn')!.style.display = 'block';
  calculateTotalEstimates();
}
