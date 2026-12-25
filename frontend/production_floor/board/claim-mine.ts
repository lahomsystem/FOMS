/** '어제부터 내 작업' 단추의 작은 창과, 찾아간 카드에 두르는 테두리. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { partNow } from './claim-block';
import { isBeforeToday } from './claim-dates';

const popup = (): HTMLElement | null => root.querySelector<HTMLElement>('[data-pp-mpop]');
const chip = (): HTMLElement | null => root.querySelector<HTMLElement>('[data-pp-mchip]');

function setOpen(open: boolean): void {
  const button = chip();
  const box = popup();
  if (!button || !box) return;
  box.hidden = !open;
  button.setAttribute('aria-expanded', String(open));
}

/** 카드에 테두리를 두르고 첫 카드로 화면을 옮긴다. 접힌 묶음 안에 있으면 펼친다. */
function focusCards(list: HTMLElement[]): boolean {
  const [first] = list;
  if (!first) return false;
  root.querySelectorAll('.pp-card.is-focus').forEach((card) => card.classList.remove('is-focus'));
  list.forEach((card) => card.classList.add('is-focus'));
  const fold = first.closest<HTMLDetailsElement>('[data-pp-fold]');
  if (fold) fold.open = true;
  first.scrollIntoView({ block: 'center' });
  return true;
}

/** 지금 보이는 장. `day` 를 주면 그 날의 장만 찾는다. */
function shownPane(day: string): HTMLElement | undefined {
  const panes = root.querySelectorAll<HTMLElement>(day ? `[data-pp-pane="${day}"]` : '[data-pp-pane]');
  return Array.from(panes).find((pane) => pane.getClientRects().length > 0);
}

/** 어제까지 맡아 아직 작업 중인 내 카드. 단추에 적힌 장수가 세는 것과 같다. */
function oldMine(pane: Element): HTMLElement[] {
  const mine = pane.querySelectorAll<HTMLElement>('[data-pp-card][data-state="need"][data-picked-me="1"]');
  return Array.from(mine).filter((card) => isBeforeToday(attr(card, 'data-picked-day')));
}

/** [보기]가 이미 열려 있는 날과 파트를 가리키면 다시 읽지 않고 그 카드로 간다. */
function goToMine(link: HTMLAnchorElement): boolean {
  const asked = new URL(link.href, window.location.href).searchParams;
  const pane = shownPane(asked.get('day') ?? '');
  const part = partNow();
  if (!pane || (asked.get('part') || part) !== part) return false;
  return focusCards(oldMine(pane));
}

/** 다른 날에서 [보기]로 왔거나 주소가 주문을 가리키면 그 카드로 간다. */
export function focusOnArrival(): void {
  const pane = shownPane('');
  if (!pane) return;
  if (window.location.hash === '#pp-mine' && focusCards(oldMine(pane))) return;
  focusCards(Array.from(pane.querySelectorAll<HTMLElement>('.pp-card.is-focus')));
}

/** 단추나 작은 창 안의 [보기]를 눌렀으면 처리하고 true 를 준다. 그 밖을 누르면 작은 창을 닫는다. */
export function clickedChip(target: Element, event: MouseEvent): boolean {
  const link = target.closest<HTMLAnchorElement>('[data-pp-mpop] a');
  if (link && !event.ctrlKey && !event.metaKey && goToMine(link)) {
    event.preventDefault();
    setOpen(false);
    return true;
  }
  if (target.closest('[data-pp-mchip]')) {
    setOpen(!!popup()?.hidden);
    return true;
  }
  if (!target.closest('[data-pp-mpop]')) setOpen(false);
  return false;
}

export function closePopup(): void {
  const box = popup();
  if (!box || box.hidden) return;
  setOpen(false);
  chip()?.focus();
}
