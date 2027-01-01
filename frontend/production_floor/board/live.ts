/**
 * 도면팀이 도면을 새로 보내면 열려 있는 화면을 곧바로 새 도면으로 바꾼다.
 * 서버가 알려 주면 표시를 바로 받고, 받은 도면 목록이 화면의 카드와 다르면 화면을 다시 받는다.
 */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { type Hooks, hooks } from '../lib/links';
import { cardsOf, forgetOpened, NO_DRAWING, paint, paintSoon, remember, stopPainting } from './live-fresh';
import { onDrawingChanged } from './live-socket';
import { watchedOrders } from './sync-request';

const RETRY_MS = 700;
const MOST_RETRIES = 6;

/** 주문마다 앞서 받은 도면 목록. */
const seen = new Map<string, string[]>();
/** 주문마다 화면을 다시 받게 한 도면 목록. 같은 목록으로 되풀이해 받지 않는다. */
const handled = new Map<string, string>();
/** 주문마다 앞서 받은 보류 글. */
const heldSeen = new Map<string, string>();
/** 화면을 다시 받지 못했는지. 다음에 표시를 받을 때 다시 받는다. */
let missed = false;
/** 화면이 가려져 못 받은 것이 있는지. */
let waiting = false;

const signature = (keys: string[]): string => JSON.stringify([...keys].sort());

/** 화면을 다시 받아야 하면 true 다. 공장으로 거른 화면은 카드가 목록보다 적을 수 있어 수만으로는 가리지 않는다. */
function drawingsChanged(orderId: string, drawings: string[]): boolean {
  const keys = cardsOf(orderId).map((card) => attr(card, 'data-key'));
  const shown = keys.filter((key) => key && key !== NO_DRAWING);
  const now = signature(drawings);
  const before = seen.get(orderId);
  seen.set(orderId, drawings);
  const changed = shown.some((key) => !drawings.includes(key))
    || (keys.includes(NO_DRAWING) && drawings.length > 0)
    || (before !== undefined && signature(before) !== now);
  if (!changed || handled.get(orderId) === now || !hooks()?.flowReload) return false;
  handled.set(orderId, now);
  const known = before ?? shown;
  remember(orderId, drawings.filter((key) => !known.includes(key)));
  return true;
}

/** 보류를 걸거나 풀어 카드의 표가 달라져야 하면 true 다. 같은 글로 되풀이해 받지 않는다. */
function holdChanged(orderId: string, now: unknown): boolean {
  if (typeof now !== 'string' || heldSeen.get(orderId) === now || !hooks()?.flowReload) return false;
  const cards = cardsOf(orderId);
  if (cards.length) heldSeen.set(orderId, now);
  return cards.some((card) => !card.hasAttribute('data-pp-elsewhere') && attr(card, 'data-pp-hold') !== now);
}

const liveSeen: Hooks['liveSeen'] = (blocks) => {
  if (!root.isConnected) return;
  let reload = missed;
  missed = false;
  for (const [orderId, order] of Object.entries(blocks)) {
    const drawings = order?.dkeys;
    if (Array.isArray(drawings) && drawingsChanged(orderId, drawings as string[])) reload = true;
    if (holdChanged(orderId, order?.hold)) reload = true;
  }
  if (reload) hooks()?.flowReload?.();
  paintSoon();
};

/** 표시를 바로 받는다. 이미 받는 중이면 잠깐 뒤에, 화면이 가려져 있으면 다시 보일 때 받는다. */
function syncNow(tries: number): void {
  const syncTick = hooks()?.syncTick;
  if (!syncTick || !root.isConnected) return;
  if (syncTick()) waiting = false;
  else if (document.visibilityState !== 'visible') waiting = true;
  else if (tries < MOST_RETRIES) window.setTimeout(() => syncNow(tries + 1), RETRY_MS);
}

function onSignal(orderId: string): void {
  if (cardsOf(orderId).length || watchedOrders().includes(orderId)) syncNow(0);
}

function onMissed(): void {
  missed = true;
}

function onVisible(): void {
  if (document.visibilityState !== 'visible' || !waiting) return;
  waiting = false;
  hooks()?.syncTick?.();
}

export function startLive(): void {
  offer('__FOMS_PROD_PARTS_BOUND', { ...hooks(), liveSeen }, { forOldScripts: true });
  const stopSocket = onDrawingChanged(onSignal);
  document.addEventListener('click', forgetOpened, true);
  document.addEventListener('visibilitychange', onVisible);
  document.addEventListener('foms:prod-flow-missed', onMissed);
  // 화면을 다시 받거나 카드를 고치면 표시가 사라지므로 다시 붙인다.
  const watch = new MutationObserver(paintSoon);
  watch.observe(root, { childList: true, subtree: true });
  stopWhenRemoved(root, [
    stopSocket,
    () => document.removeEventListener('click', forgetOpened, true),
    () => document.removeEventListener('visibilitychange', onVisible),
    () => document.removeEventListener('foms:prod-flow-missed', onMissed),
    () => watch.disconnect(),
    stopPainting,
  ]);
  paint();
}
