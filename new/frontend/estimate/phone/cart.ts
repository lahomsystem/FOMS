/** 휴대폰 화면의 담은 견적. 카드를 누르면 바로 아래에서 고친다. */
import { loadEstimateToInputForm } from '../list/load-to-form';
import { getEditingEstimateId } from '../state';
import { closeEditor, isEditorLost, moveEditorAfterCard, openEditor, pulse } from './editor';
import { calcText, watchRows } from './mirror';

const LIST = 'estimatesListContainer';
const CARD = '.card[data-estimate-id]';
/** 지우기와 이름 고치기는 카드를 여는 일이 아니다. */
const OWN_BUTTONS = '.delete-estimate-btn, .edit-estimate-name-btn, .estimate-display-name-input, .estimate-display-name-save-btn, .estimate-display-name-cancel-btn';

let shownTotal: string | null = null;

function syncTotal(list: Element): void {
  const total = document.querySelector<HTMLElement>('[data-wd-hero]')!;
  const price = calcText('totalAllFinalPrice') || '0원';
  if (shownTotal !== null && price !== shownTotal) pulse(total);
  total.textContent = price;
  shownTotal = price;
  document.querySelector('[data-wd-hero-count]')!.textContent = `견적 ${list.querySelectorAll(CARD).length}건`;
  document.querySelector('[data-wd-hero-coupon]')!.textContent = document.getElementById('totalAllCouponInfo') ? calcText('totalAllCouponInfo') : '쿠폰가 미적용';
}

function openCard(event: Event): void {
  const target = event.target as Element;
  const card = target.closest<HTMLElement>(CARD);
  if (!card || target.closest(OWN_BUTTONS)) return;
  event.preventDefault();
  event.stopPropagation();
  const id = card.dataset.estimateId!;
  loadEstimateToInputForm(id);
  // 고치던 것을 두고 가지 않겠다고 했으면 열지 않는다.
  if (String(getEditingEstimateId()) !== id) return;
  document.querySelector('.wd-card-editing')?.classList.remove('wd-card-editing');
  card.classList.add('wd-card-editing');
  moveEditorAfterCard(card);
  openEditor((card.querySelector('.estimate-display-name')?.textContent || '견적 편집').trim());
}

/** 큰 화면에 맞춰 요소에 바로 적힌 모양을 떼어야 휴대폰 모양이 먹는다. */
function dropWideLook(list: Element): void {
  for (const element of list.querySelectorAll(`${CARD} [style], #totalEstimatesSummary [style]`)) element.removeAttribute('style');
}

function textIn(item: Element, selector: string): string {
  return item.querySelector(selector)?.textContent?.trim() ?? '';
}

/** 옵션이나 비고가 없는 카드에서는 그 줄을 감춘다. */
function hideEmptyLines(list: Element): void {
  for (const item of list.querySelectorAll(`${CARD} .estimate-card-item`)) {
    const noOptions = item.querySelector('.estimate-header-options')
      && ['', '0'].includes(textIn(item, '.estimate-price').replace(/[^0-9]/g, ''))
      && ['', '없음'].includes(textIn(item, '.estimate-detail-options'));
    const noNotes = item.querySelector('.estimate-header-notes') && !textIn(item, '.estimate-detail-notes');
    item.classList.toggle('wd-hide-empty', Boolean(noOptions || noNotes));
  }
}

function fitCards(list: Element): void {
  dropWideLook(list);
  hideEmptyLines(list);
}

export function startCart(): void {
  const list = document.getElementById(LIST);
  if (!list) return;
  const redrawn = (): void => {
    fitCards(list);
    // 목록을 그린 뒤 0.01초에 모양을 한 번 더 적으므로 그다음에 다시 뗀다.
    setTimeout(() => fitCards(list), 30);
  };
  redrawn();
  watchRows(list, redrawn);
  list.addEventListener('click', openCard);
  watchRows(list, () => {
    syncTotal(list);
    if (document.body.classList.contains('wd-editing') && isEditorLost()) closeEditor();
  }, { subtree: true });
  syncTotal(list);
}
