/** 왼쪽의 저장된 견적 목록. 찾고, 입력 칸으로 불러오고, 주문과 잇고, 지운다. */
import { html, setHtml } from '../../shell/html';
import { readAnswer, textOf } from '../base/answer';
import type { Id, SavedEstimate } from '../base/types';
import { deriveSavedEstimateUnitSummary } from '../money/unit-price';
import { fillElementWithLines } from '../money/unit-price-view';
import { getProducts, onProductsChange } from '../state';
import { openSavedEstimate } from './open';
import { matchOrder } from './order-match';
import { rowHtml } from './sidebar-row';

const HIDDEN_ON_PHONE = 'saved-estimate-item--hidden-mobile';

/** 단가 줄과 그 견적. 제품 목록이 견적보다 늦게 오면 단가 줄만 다시 채운다. */
let unitPriceRows: { element: Element | null; saved: SavedEstimate }[] = [];

function show(id: string, shown: boolean): void {
  const element = document.getElementById(id);
  if (element) element.style.display = shown ? 'block' : 'none';
}

function searchText(): string {
  return document.querySelector<HTMLInputElement>('#sidebarSearchInput')?.value ?? '';
}

function fillUnitPrices(): void {
  for (const { element, saved } of unitPriceRows) {
    fillElementWithLines(element, deriveSavedEstimateUnitSummary(saved, getProducts()), { fallbackText: '단가 정보 없음' });
  }
}

function listenRow(row: Element, saved: SavedEstimate): void {
  const customer = saved.customer_name || '';
  row.querySelector('.load-estimate-btn')?.addEventListener('click', () => {
    if (confirm(`'${customer}' 님의 견적을 불러오시겠습니까?\n현재 작성 중인 내용은 사라질 수 있습니다.`)) openSavedEstimate(saved);
  });
  row.querySelector('.match-order-btn')?.addEventListener('click', () => void matchOrder(Number(saved.id), customer));
  row.querySelector('.delete-estimate-btn')?.addEventListener('click', () => {
    const question = `'${customer}' 님의 견적을 삭제하시겠습니까?\n\n⚠️ 삭제된 견적은 복구할 수 없습니다.`;
    if (confirm(question)) void deleteEstimate(saved.id);
  });
}

function drawRows(list: Element, estimates: readonly SavedEstimate[]): void {
  setHtml(list, html`${estimates.map(rowHtml)}`);
  const rows = Array.from(list.children);
  estimates.forEach((saved, i) => listenRow(rows[i]!, saved));
  unitPriceRows = estimates.map((saved, i) => ({ element: rows[i]!.querySelector('.saved-estimate-unit-meta'), saved }));
  fillUnitPrices();
  // 주문 화면 옆 좁은 칸에서는 맨 위 견적 하나만 보인다. 휴대폰의 아래에서 올라오는 창에서는 CSS 가 모두 보여 준다.
  const isPhone = window.matchMedia('(max-width: 576px)').matches;
  rows.forEach((row, i) => row.classList.toggle(HIDDEN_ON_PHONE, isPhone && i > 0));
}

/** 목록을 다시 받는다. 실패해도 던지지 않는다. */
export async function loadSidebarEstimates(customerName = ''): Promise<void> {
  const list = document.getElementById('savedEstimatesList');
  if (!list) return;
  show('savedEstimatesLoading', true);
  show('noSavedEstimates', false);
  list.textContent = '';
  unitPriceRows = [];
  const search = customerName ? `&customer_name=${encodeURIComponent(customerName)}` : '';
  try {
    const answer = await readAnswer<{ estimates?: SavedEstimate[] }>(
      await fetch(`/api/wdcalculator/search-estimates?_t=${Date.now()}${search}`),
    );
    show('savedEstimatesLoading', false);
    if (answer.success && Array.isArray(answer.estimates) && answer.estimates.length) drawRows(list, answer.estimates);
    else show('noSavedEstimates', true);
  } catch (error) {
    show('savedEstimatesLoading', false);
    setHtml(list, html`<div class="text-danger small">저장된 견적을 불러오지 못했습니다.</div>`);
    alert(textOf(error, '저장된 견적을 불러오지 못했습니다.'));
  }
}

async function deleteEstimate(id: Id | undefined): Promise<void> {
  const failed = '견적 삭제 중 오류가 발생했습니다.';
  try {
    const answer = await readAnswer(await fetch(`/api/wdcalculator/estimate/${id}`, { method: 'DELETE' }));
    if (answer.success) await loadSidebarEstimates(searchText());
    else alert(answer.message || failed);
  } catch (error) {
    alert(textOf(error, failed));
  }
}

export function startSidebar(): void {
  const search = (): void => void loadSidebarEstimates(searchText());
  document.getElementById('sidebarSearchBtn')?.addEventListener('click', search);
  document.getElementById('refreshEstimatesBtn')?.addEventListener('click', search);
  document.getElementById('sidebarSearchInput')?.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    search();
  });
  onProductsChange(fillUnitPrices);
}
