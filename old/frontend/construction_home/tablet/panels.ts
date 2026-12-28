/** 태블릿 작업 화면의 집 목록과, 고른 집의 도면 · 확인 칸. */

import { pageZoom } from '../../shell/zoom';
import { dayCount, emptyHint, emptyTitle, matchesRange } from './range';

const WORK = '.foms-construction-workmode';
const CARD = '.foms-cwork-card';
const DATE = 'data-cwork-date';
/** 돌아가기 줄 바로 아래에 붙지 않게 띄우는 틈. */
const GAP_PX = 8;

export const RANGE_CHIP = '.foms-cwork-chip[data-cwork-range]';

const all = (root: ParentNode, selector: string): HTMLElement[] => Array.from(root.querySelectorAll<HTMLElement>(selector));

function setHidden(root: ParentNode, selector: string, hidden: boolean): void {
  const node = root.querySelector<HTMLElement>(selector);
  if (node) node.hidden = hidden;
}

function setText(root: ParentNode, selector: string, text: string): void {
  const node = root.querySelector(selector);
  if (node) node.textContent = text;
}

/** 도면 칸과 확인 칸에서 그 집 것만 보인다. null 이면 모두 감춘다. */
function showOnly(root: ParentNode, orderId: string | null): void {
  for (const name of ['data-cwork-panel', 'data-cwork-confirm']) {
    for (const panel of all(root, `[${name}]`)) panel.hidden = orderId === null || panel.getAttribute(name) !== orderId;
  }
}

/** 그 집을 켜고 도면 칸과 확인 칸을 바꾼다. */
export function activateCard(root: ParentNode, orderId: string | null): void {
  if (!orderId) return;
  for (const card of all(root, CARD)) card.classList.toggle('is-active', card.getAttribute('data-order-id') === orderId);
  showOnly(root, orderId);
}

/** 보일 집이 없으면 목록과 가운데 칸에 안내를 띄우고 나머지를 감춘다. */
function showEmpty(work: HTMLElement, title: string, hint: string): void {
  setText(work, '[data-cwork-empty-title]', title);
  setText(work, '[data-cwork-empty-hint]', hint);
  showOnly(work, null);
}

/** 고른 기간의 집만 보인다. 켜져 있던 집이 가려지면 첫 집을 켠다. */
export function applyRange(chip: HTMLElement): void {
  const work = chip.closest<HTMLElement>(WORK);
  if (!work) return;
  const range = chip.getAttribute('data-cwork-range') ?? '';
  for (const each of all(work, '.foms-cwork-chip')) each.classList.toggle('is-active', each === chip);
  const today = dayCount(work.getAttribute('data-cwork-today'));
  const cards = all(work, CARD);
  for (const card of cards) card.hidden = !matchesRange(card.getAttribute(DATE), range, today);
  const shown = cards.filter((card) => !card.hidden);
  setText(work, '[data-cwork-count]', String(shown.length));
  setHidden(work, '[data-cwork-empty]', shown.length > 0);
  setHidden(work, '[data-cwork-viewer-empty]', shown.length > 0);
  const target = shown.find((card) => card.classList.contains('is-active')) ?? shown[0];
  if (target) activateCard(work, target.getAttribute('data-order-id'));
  else showEmpty(work, emptyTitle(range), emptyHint(cards.map((card) => card.getAttribute(DATE)), range, today));
}

/** 서버는 모든 날의 집을 그려 보내므로, 켜져 있는 기간 단추에 맞춰 한 번 거른다. */
export function applyCurrentRange(root: ParentNode): void {
  const chip = root.querySelector<HTMLElement>(`${WORK} .foms-cwork-chip.is-active[data-cwork-range]`)
    ?? root.querySelector<HTMLElement>(`${WORK} ${RANGE_CHIP}`);
  if (chip) applyRange(chip);
}

/** 집을 눌러 들어왔을 때 그 집이 왼쪽 목록 밖에 있으면 목록만 민다. 화면 전체는 밀지 않는다. */
export function revealActiveCard(root: ParentNode): void {
  const list = root.querySelector<HTMLElement>(`${WORK}[data-cwork-mode] .foms-cwork-timeline`);
  const card = list?.querySelector<HTMLElement>(`${CARD}.is-active`);
  if (!list || !card || !list.clientHeight) return;
  const headHeight = list.querySelector<HTMLElement>('.foms-cwork-back')?.offsetHeight ?? 0;
  const top = (card.getBoundingClientRect().top - list.getBoundingClientRect().top) / pageZoom() + list.scrollTop;
  const above = top < list.scrollTop + headHeight;
  const below = top + card.offsetHeight > list.scrollTop + list.clientHeight;
  if (above || below) list.scrollTop = Math.max(0, top - headHeight - GAP_PX);
}
