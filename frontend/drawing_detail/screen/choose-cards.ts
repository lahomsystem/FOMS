/** 전달 창과 수정 요청 창에서 도면 카드를 고른다. */
import { all, byId } from './page';
import { previewCard, previewFirstCard } from './revision-preview';

const TARGET_CARDS = '#dw-transfer-target-cards .drawing-target-card';
const TARGET_BOX = '.drawing-target-checkbox';
const REVISION_CARDS = '#dw-revision-target-cards .drawing-target-card';
const REVISION_BOX = '.revision-target-checkbox';
const PENDING = '#dw-transfer-pending-cards .dw-pending-checkbox';

function setChosen(card: Element, boxSelector: string, isChosen: boolean): void {
  const box = card.querySelector<HTMLInputElement>(boxSelector);
  if (box) box.checked = isChosen;
  card.classList.toggle('selected', isChosen);
}

const isChosen = (card: Element, boxSelector: string): boolean => Boolean(card.querySelector<HTMLInputElement>(boxSelector)?.checked);

/** 하나라도 고르지 않은 것이 있으면 모두 고르고, 다 골랐으면 모두 푼다. */
function toggleAll(cards: Element[], boxSelector: string): void {
  const isAllChosen = cards.every((card) => isChosen(card, boxSelector));
  cards.forEach((card) => setChosen(card, boxSelector, !isAllChosen));
}

export function toggleTarget(card: Element): void {
  setChosen(card, TARGET_BOX, !isChosen(card, TARGET_BOX));
}

export function toggleAllTargets(): void {
  toggleAll(all(TARGET_CARDS), TARGET_BOX);
}

export function toggleRevisionTarget(card: HTMLElement): void {
  setChosen(card, REVISION_BOX, !isChosen(card, REVISION_BOX));
  previewCard(card);
}

export function toggleAllRevisionTargets(): void {
  toggleAll(all(REVISION_CARDS), REVISION_BOX);
  previewFirstCard();
}

function setPending(isPicked: (box: HTMLInputElement) => boolean): void {
  const boxes = all<HTMLInputElement>(PENDING);
  boxes.forEach((box) => { box.checked = isPicked(box); });
  const button = byId('dw-pending-select-toggle');
  if (button) button.textContent = boxes.every(({ checked }) => checked) ? '전체 해제' : '전체 선택';
}

/** 전달 대기 도면을 모두 고르거나 모두 푼다. */
export function toggleAllPending(): void {
  const isAnyLeft = all<HTMLInputElement>(PENDING).some(({ checked }) => !checked);
  setPending(() => isAnyLeft);
}

/** 전달 모드에 맞춰 창의 칸을 보이거나 감춘다. */
export function followMode(): void {
  const mode = byId<HTMLSelectElement>('dw-transfer-mode')?.value;
  const wrap = byId('dw-transfer-target-wrap');
  all('#dwTransferModal [data-dw-keep-hide]').forEach((part) => { part.hidden = mode === 'KEEP'; });
  if (wrap) wrap.style.display = mode === 'REPLACE' ? 'block' : 'none';
  const cards = all(TARGET_CARDS);
  if (mode !== 'REPLACE') {
    cards.forEach((card) => setChosen(card, TARGET_BOX, false));
    return;
  }
  // 도면이 한 장뿐이면 바꿀 것도 그 한 장이라 미리 골라 둔다.
  const [only] = cards;
  if (only && cards.length === 1 && !isChosen(only, TARGET_BOX)) setChosen(only, TARGET_BOX, true);
}

/**
 * 전달 창을 열 때마다 전달 대기 도면을 모두 고른 채로 시작한다. 펜으로 최종 저장하기 전에 만든 도면은 고르지 않는다.
 * 그대로 보내면 펜으로 적은 내용이 빠진다.
 */
export function startTransferModal(): void {
  const modal = byId('dwTransferModal');
  modal?.addEventListener('show.bs.modal', () => {
    followMode();
    setPending(({ dataset }) => dataset.olderThanPen !== '1');
  });
  // 이 파일이 늦게 와서 창이 먼저 열려 있으면 모드에 맞는 칸을 지금 보인다.
  if (modal?.classList.contains('show')) followMode();
}
