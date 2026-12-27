/** 판 머리의 장수 글과 [남은 N장 모두 기본] 단추. 카드 하나가 바뀔 때마다 그만큼 더하고 뺀다. */

import { attr, el } from '../lib/dom';
import { type Card, others } from './parts-others';

const COUNTS = ['need', 'done', 'unseen', 'left'] as const;

/** 카드 한 장이 칸마다 더하는 수. */
type Share = Record<(typeof COUNTS)[number], number>;

/** 한꺼번에 '기본'으로 할 수 있는 카드인지. 막힌 카드와 도면 없는 주문은 뺀다. */
export function bulkable(card: Card): boolean {
  return attr(card, 'data-state') === 'none' && !attr(card, 'data-pp-block') && attr(card, 'data-order-card') !== '1';
}

export function shareOf(card: Card): Share {
  if (card.hasAttribute('data-pp-away')) return { need: 0, done: 0, left: 0, unseen: 0 };
  return {
    need: Number(attr(card, 'data-in-need') === '1'),
    done: Number(attr(card, 'data-in-done') === '1'),
    left: Number(!/^(done|basic|hand)$/.test(attr(card, 'data-state'))),
    unseen: Number(bulkable(card)),
  };
}

/** `word` 는 '안 본 도면'처럼 파트마다 다른 글이다. */
export function paintUnseen(pane: Element, delta: number, word: string | undefined): void {
  const text = pane.querySelector('[data-pp-unseen-text]');
  if (!text) return;
  const left = Math.max(0, Number(attr(text, 'data-pp-unseen-text')) + delta);
  text.setAttribute('data-pp-unseen-text', String(left));
  text.textContent = word + (left ? ' ' : ' 없어요');
  if (left) text.append(el('b', '', String(left)), '장');
}

function paintBulk(pane: Element): void {
  const button = pane.querySelector<HTMLElement>('[data-pp-act="bulk"]');
  if (!button) return;
  const left = Number(button.querySelector('[data-pp-count="unseen"]')?.textContent);
  button.hidden = !left;
  const all = button.querySelector<HTMLElement>('[data-pp-all]');
  if (all) all.hidden = left === 1;
}

export function bumpCounts(pane: Element, before: Share, after: Share): void {
  for (const name of COUNTS) {
    const delta = after[name] - before[name];
    if (!delta) continue;
    pane.querySelectorAll(`[data-pp-count="${name}"]`).forEach((node) => {
      node.textContent = String(Math.max(0, Number(node.textContent) + delta));
    });
  }
  paintUnseen(pane, after.unseen - before.unseen, others.basic.unseen);
  paintBulk(pane);
}
