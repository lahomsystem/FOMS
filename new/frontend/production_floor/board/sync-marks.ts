/**
 * 받아 온 도면 표시로 바뀐 카드만 고친다.
 * 확인 창에 걸렸거나 말풍선이 열린 카드는 건너뛰고 false 를 돌려준다. 그러면 다음에 같은 때부터 다시 받는다.
 */

import { safeJsonParse } from '../lib/dom';
import { cfg, root } from '../lib/home';
import { type Cards, cards as findCards, claim, type CrewView, finish as findFinish, hooks } from '../lib/links';
import type { Synced, SyncMark } from './sync-request';

type Card = HTMLElement;

/** 카드가 이미 그 표시인지. 같이 작업하는 사람들과 저마다 끝냈는지(`sig`)까지 본다. */
function sameMark(card: Card, mark: SyncMark): boolean {
  const now = mark.crew ?? {};
  const seen = safeJsonParse<CrewView>(card.getAttribute('data-pp-crew'), {});
  return card.getAttribute('data-state') === (mark.state || 'none')
    && card.getAttribute('data-picked-name') === (mark.picked_by_name || '')
    && card.getAttribute('data-done-name') === (mark.done_by_name || '')
    && (seen.sig || '') === (now.sig || '') && (seen.me || 'none') === (now.me || 'none') && (seen.basic || '') === (now.basic || '');
}

/** 카드에 적힌 다른 파트의 글을 고친다. 바뀐 것이 없으면 false 다. */
function setOther(card: Card, { part, tone, word }: SyncMark): boolean {
  const span = card.querySelector(`[data-pp-other="${part}"]`);
  if (!span || !tone || span.classList.contains(`pp-w-${tone}`)) return false;
  const label = span.querySelector('i');
  span.className = `fph-by pp-w-${tone}`;
  span.textContent = '';
  if (label) span.append(label);
  span.append(` ${word || ''}`);
  return true;
}

/** 남의 공장 카드에 적을 글. 서버가 화면을 그릴 때 적는 글과 같아야 한다. */
function elsewhereLine({ state, crew, picked_by_name: picker, done_by_name: finisher }: SyncMark): string {
  if (state === 'need') {
    const who = crew?.who || picker;
    return who ? `${who} 작업 중` : '작업 중';
  }
  if (state === 'done') {
    const who = crew?.done || finisher;
    return `${cfg.label || ''} 완료${who ? ` · ${who}` : ''}`;
  }
  if (state !== 'basic') return '미정';
  return `${cfg.basic?.word || '기본'}${finisher ? ` · ${finisher}` : ''}`;
}

function applyElsewhere(mark: SyncMark): void {
  root.querySelectorAll<Card>(`[data-pp-elsewhere][data-order-id="${mark.order_id}"]`).forEach((card) => {
    if (card.getAttribute('data-key') !== mark.drawing_key) return;
    const text = card.querySelector('[data-pp-elsewhere-text]');
    if (mark.part !== cfg.part) setOther(card, mark);
    else if (text) text.textContent = elsewhereLine(mark);
  });
}

function applyToCard(cards: Cards, card: Card, mark: SyncMark): void {
  // 파트가 섞인 화면에서는 카드마다 파트가 다르다.
  if (mark.part !== (card.getAttribute('data-part') || cfg.part)) {
    if (!setOther(card, mark)) return;
    // 앞 파트가 모두 끝나면 검수 카드가 열린다.
    claim()?.recheck(card);
    document.dispatchEvent(new CustomEvent('foms:part-card-updated', { detail: { key: mark.drawing_key } }));
  } else if (!sameMark(card, mark)) {
    cards.apply(card, mark);
    hooks()?.flowSynced?.(card, mark);
  }
}

export function applyMarks(marks: SyncMark[]): boolean {
  const cards = findCards();
  if (!cards) return false;
  let complete = true;
  for (const mark of marks) {
    applyElsewhere(mark);
    const found = cards.find(mark.order_id, mark.drawing_key);
    if (!found.length) hooks()?.flowOrphan?.(mark);
    for (const card of found) {
      if (cards.held(card)) complete = false;
      else applyToCard(cards, card, mark);
    }
  }
  return complete;
}

/** 막힌 주문의 카드에 까닭을 적고, 풀렸으면 단추를 되돌린다. `force` 면 건너뛰는 카드 없이 모두 고친다. */
export function applyBlocks(blocks: Synced['blocks'], force: boolean): boolean {
  const cards = findCards();
  if (!cards) return true;
  let complete = true;
  for (const [id, order] of Object.entries(blocks)) {
    for (const card of cards.find(id)) {
      if (!force && cards.held(card)) complete = false;
      else cards.block(card, order?.keys?.[String(card.getAttribute('data-key'))] || order?.all || null);
    }
  }
  return complete;
}

/** 검수 카드에 [제작 완료]를 넣거나 뺀다. */
export function applyFinish(finish: Synced['finish']): boolean {
  const cards = findCards();
  const buttons = findFinish();
  if (!cards || !buttons) return true;
  let complete = true;
  for (const [id, offer] of Object.entries(finish)) {
    if (cards.find(id).some(cards.held)) complete = false;
    else buttons.set(id, offer || null);
  }
  return complete;
}
