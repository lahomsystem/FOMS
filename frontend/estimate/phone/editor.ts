/** 휴대폰 화면의 편집 상자. 새 견적은 목록 위에서, 담은 견적은 그 카드 바로 아래에서 고친다. */
import { calcText } from './mirror';

/** 닫는 움직임이 끝난 뒤에 제자리로 옮긴다. */
const CLOSE_MS = 280;

let box: HTMLElement | null = null;
let shownPrice: string | null = null;

export function setEditorBox(element: HTMLElement): void {
  box = element;
}

export function moveEditorHome(): void {
  const master = document.querySelector('.wd-master');
  if (box && master) master.insertBefore(box, master.querySelector('.wd-cart-head'));
}

export function moveEditorAfterCard(card: Element): void {
  const place = card.closest("#estimatesListContainer > .row > [class*='col-']") ?? card;
  if (box) place.after(box);
}

/** 목록을 새로 그려 편집 상자가 화면에서 떨어져 나갔는지. */
export function isEditorLost(): boolean {
  return !document.body.contains(box);
}

function countText(list: string, item: string): string {
  return `${document.querySelectorAll(`${list} ${item}`).length}개`;
}

function setBadge(key: string, text: string): void {
  const badge = document.querySelector(`[data-esec-badge="${key}"]`);
  if (badge) badge.textContent = text;
}

/** 묶음 이름 옆의 개수. 옵션은 금액이 있으면 합계를 보여 준다. */
function updateBadges(): void {
  const options = countText('#additionalOptionsContainer', '.additional-option-item');
  const notes = countText('#notesContainer', '.note-item');
  const sum = calcText('totalAdditionalPrice');
  setBadge('base', countText('#baseComponentsContainer', '.base-component-row'));
  setBadge('opt', options === '0개' ? '' : sum && sum !== '0원' ? sum : options);
  setBadge('note', notes === '0개' ? '' : notes);
}

/** 값이 바뀌면 숫자가 한 번 뛴다. 그리던 움직임을 처음부터 다시 돌리려고 자리를 한 번 재게 한다. */
export function pulse(element: HTMLElement): void {
  element.classList.remove('wd-pulse');
  void element.offsetWidth;
  element.classList.add('wd-pulse');
}

export function syncEditorPrice(): void {
  const out = document.querySelector<HTMLElement>('[data-wd-efinal]');
  if (!out || !document.getElementById('finalPrice')) return;
  const price = calcText('finalPrice') || '0원';
  if (shownPrice !== null && price !== shownPrice) pulse(out);
  out.textContent = price;
  shownPrice = price;
  updateBadges();
}

function setText(selector: string, text: string): void {
  const element = document.querySelector(selector);
  if (element) element.textContent = text;
}

export function openEditor(name: string): void {
  setText('[data-wd-esub]', name);
  setText('.wd-editor__title', name && name !== '새 견적' ? '견적 편집' : '새 견적');
  document.body.classList.add('wd-editing');
  setTimeout(() => box?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 60);
  syncEditorPrice();
}

export function closeEditor(): void {
  document.body.classList.remove('wd-editing');
  document.querySelector('.wd-card-editing')?.classList.remove('wd-card-editing');
  setTimeout(moveEditorHome, CLOSE_MS);
}
