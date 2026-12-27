/**
 * 도면이 방금 바뀐 카드에 '방금 도면 바뀜'을 붙인다. 그 도면을 크게 보면 뗀다.
 * 무엇이 바뀌었는지는 기기마다 따로 기억하고 사흘이 지나면 잊는다.
 */

import { attr, el } from '../lib/dom';
import { T } from '../lib/words';
import { allCards } from './sync-request';

type Card = HTMLElement;

/** `주문|도면` 마다 바뀐 것을 안 때. */
type Fresh = Record<string, number>;

const STORE_KEY = 'foms.prod.drawingFresh.v1';
const KEEP_MS = 3 * 24 * 3600 * 1000;
const PAINT_WAIT_MS = 60;

/** 도면이 없는 주문의 카드가 도면 자리에 적어 두는 글. */
export const NO_DRAWING = '@order';

let timer = 0;

export const cardsOf = (orderId: string): Card[] => allCards().filter((card) => attr(card, 'data-order-id') === orderId);

const entryKey = (orderId: string, key: string): string => `${orderId}|${key}`;

/** 기억을 못 읽는 기기에서는 빈 것으로 본다. */
function readStore(): Record<string, unknown> {
  try {
    const data = JSON.parse(window.localStorage.getItem(STORE_KEY) || '{}') as unknown;
    return data && typeof data === 'object' && !Array.isArray(data) ? data as Record<string, unknown> : {};
  } catch {
    return {};
  }
}

function writeStore(data: Fresh): void {
  try {
    window.localStorage.setItem(STORE_KEY, JSON.stringify(data));
  } catch {
    // 기억을 못 하는 기기에서는 표시를 붙이지 않을 뿐이다.
  }
}

/** 오래된 것은 지우고 남은 것을 돌려준다. */
function freshStore(): Fresh {
  const all = Object.entries(readStore());
  const now = Date.now();
  const kept = all.filter((entry): entry is [string, number] => typeof entry[1] === 'number' && now - entry[1] < KEEP_MS);
  const fresh: Fresh = {};
  for (const [name, at] of kept) fresh[name] = at;
  if (kept.length < all.length) writeStore(fresh);
  return fresh;
}

export function remember(orderId: string, keys: string[]): void {
  const data = freshStore();
  const now = Date.now();
  for (const key of keys) if (key && key !== NO_DRAWING) data[entryKey(orderId, key)] = now;
  writeStore(data);
}

/** 크게 볼 수 있는 이 공장의 카드에만, 한 번만 붙인다. */
const canBadge = (card: Card): boolean => (
  !card.hasAttribute('data-pp-elsewhere') && !card.querySelector('[data-pp-fresh]') && card.querySelector('[data-pp-open]') !== null);

export function paint(): void {
  for (const name of Object.keys(freshStore())) {
    const at = name.indexOf('|');
    const key = name.slice(at + 1);
    for (const card of cardsOf(name.slice(0, at))) {
      if (attr(card, 'data-key') !== key || !canBadge(card)) continue;
      const badge = el('p', 'pp-fresh', T('방금 도면 바뀜'));
      badge.setAttribute('data-pp-fresh', '1');
      card.insertBefore(badge, card.querySelector('.pp-duerow'));
    }
  }
}

/** 카드가 잇달아 바뀌면 모아서 한 번만 붙인다. */
export function paintSoon(): void {
  if (timer) return;
  timer = window.setTimeout(() => {
    timer = 0;
    paint();
  }, PAINT_WAIT_MS);
}

export const stopPainting = (): void => window.clearTimeout(timer);

export function forgetOpened({ target }: Event): void {
  const card = target instanceof Element ? target.closest('[data-pp-open]')?.closest('[data-pp-card]') : null;
  const badges = card?.querySelectorAll('[data-pp-fresh]');
  if (!card || !badges?.length) return;
  const data = freshStore();
  delete data[entryKey(attr(card, 'data-order-id'), attr(card, 'data-key'))];
  writeStore(data);
  badges.forEach((badge) => badge.remove());
}
