/** 카드를 담거나 끝내면 '날짜' 판과 '내 공정' · '작업 중' 화면, 위 탭 숫자를 이어서 고친다. */

import { offer } from '../../shell/hub';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { type Hooks, hooks, type Mark } from '../lib/links';
import { receiveCounts } from './flow-counts';
import { listenToDays } from './flow-day';
import { relabelByCard } from './flow-labels';
import { isAway, isMine, leave } from './flow-leave';
import { boardHere, flowTab, isCrewTab, isMineTab, isPickBoard } from './flow-place';
import { reloadDay, reloadScreen, watchWrites } from './flow-reload';

type Card = HTMLElement;

/** 도면이 온 뒤에도 남아 있는, 도면이 없던 때의 카드 이름. */
const ORDER_KEY = '@order';

/** 담은 카드를 판에서 빼고 알림 뒤에 붙일 글을 돌려준다. */
function takeOff(cards: Card[]): string {
  const board = boardHere();
  const here = cards.filter((card) => card.isConnected);
  // 크게 보기에서 끝내거나 취소한 '내 공정' 카드는 판으로 돌아와야 한다.
  if (here.some((card) => isAway(card) && !isMine(card))) reloadDay();
  const moved = here.filter((card) => !isAway(card) && isMine(card));
  if (board) moved.forEach((card) => leave(card, board));
  return moved.length ? ' · 내 공정에 담았어요' : '';
}

function flowWrote(_action: string, cards: Card[]): string {
  if (isMineTab() || isCrewTab()) reloadScreen();
  else if (flowTab() === 'crew') void receiveCounts(true);
  else if (isPickBoard()) return takeOff(cards);
  return '';
}

const myState = (mark: Mark): string => mark.crew?.me || 'none';

/** 받아 온 표시로 내 것이 되었거나 내 것이 아니게 되었으면 화면을 다시 받는다. */
function flowSynced(card: Card, mark: Mark): void {
  if (isCrewTab()) {
    reloadScreen();
  } else if (isMineTab()) {
    const stays = card.closest('[data-flow-done]') ? myState(mark) === 'done' : isMine(card);
    if (!stays) reloadScreen();
  } else if (isPickBoard() && isMine(card) !== isAway(card)) {
    reloadDay();
  }
}

function flowReload(): boolean {
  if (isMineTab() || isCrewTab()) reloadScreen();
  else reloadDay();
  return true;
}

/** '작업 중'에서 고른 파트인지. 주소에 파트가 없으면 전체다. */
function isCrewPart(part = ''): boolean {
  const chosen = new URL(window.location.href).searchParams.get('part') ?? 'all';
  return chosen === 'all' || chosen === part;
}

function isMyPart(part = ''): boolean {
  if (isCrewTab()) return isCrewPart(part);
  const screen = root.querySelector('[data-flow-screen="mine"]');
  return screen ? attr(screen, 'data-flow-parts').split(' ').includes(part) : boardHere()?.cfg.part === part;
}

/** 다른 공장의 카드로 이미 보이는 도면인지. */
const isElsewhere = ({ order_id, drawing_key }: Mark): boolean => (
  [...root.querySelectorAll('[data-pp-elsewhere]')].some((card) => (
    attr(card, 'data-order-id') === String(order_id) && attr(card, 'data-key') === drawing_key)));

const isLeftover = (mark: Mark): boolean => mark.drawing_key === ORDER_KEY && (mark.state || 'none') === 'none';

/** 새로 작업 중이 된 도면은 '작업 중'에, 반장이 나에게 준 도면은 '내 공정'에, 내 것이 아니게 되거나 끝낸 도면은 날짜 판에 나타나야 한다. */
function flowOrphan(mark: Mark): void {
  if (!isMyPart(mark.part) || isLeftover(mark) || isElsewhere(mark)) return;
  const held = myState(mark) === 'held';
  if (isCrewTab() && mark.state === 'need') reloadScreen();
  if (isMineTab() && held) reloadScreen();
  if (!isMineTab() && isPickBoard() && !held) reloadDay();
}

export function startFlow(): void {
  const added: Hooks = { flowWrote, flowSynced, flowReload, flowOrphan };
  // 앞서 내놓은 묶음을 바꾸지 않고 더한다. 옛 스크립트는 처음 받은 것을 계속 들고 있다.
  offer('__FOMS_PROD_PARTS_BOUND', Object.assign(hooks() ?? {}, added), { forOldScripts: true });
  watchWrites();
  listenToDays();
  if (isMineTab() || isCrewTab()) relabelByCard();
  void receiveCounts(false);
}
