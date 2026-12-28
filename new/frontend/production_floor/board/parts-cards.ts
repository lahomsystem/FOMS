/** 서버가 보낸 표시대로 카드를 그 자리에서 고친다. 저장한 뒤와 30초마다 받아 온 뒤에 함께 쓴다. */

import { attr } from '../lib/dom';
import type { CrewView, Mark } from '../lib/links';
import { bumpCounts, shareOf } from './parts-counts';
import { asPart, type Card, others } from './parts-others';

/** 주문이 막힌 까닭. 글은 서버가 보낸다. */
export interface Block {
  kind?: string;
  text?: string;
  why?: string;
  code?: string;
}

const BLOCK_NAMES = ['kind', 'text', 'why', 'code'] as const;
const BLOCK_ATTR = { kind: 'data-pp-block', text: 'data-pp-block-text', why: 'data-pp-block-why', code: 'data-pp-block-code' };

/** 카드의 단추 칸을 다시 그린다. 서버가 그리는 카드와 같은 규칙이다. */
export function renderAct(card: Card): void {
  const { cfg, claim, crew } = others;
  const box = card.querySelector('[data-pp-actbox]') as HTMLElement;
  // 오늘 끝낸 것을 모은 칸에서는 되돌리지 않는다.
  const writable = Boolean(others.box && cfg.writable) && !card.closest('[data-flow-done]');
  const options = { writable, mine: others.mine, label: attr(card, 'data-part-label') || cfg.label || '', cut: Boolean(cfg.basic) };
  for (const node of Array.from(box.children)) if (!node.classList.contains('pp-why')) node.remove();
  if (cfg.view_only) return;
  asPart(card, () => {
    claim?.renderTag(card, writable);
    if (!claim?.special(card, box, options)) crew?.render(card, box, options);
  });
}

const isMe = (id: unknown): boolean => id != null && String(id) === String(others.cfg.me_id);

interface Standing {
  state: string;
  /** 이 도면에서 내 몫이 어디까지인지. */
  share: string;
  inNeed: boolean;
  finished: boolean;
  doneMe: boolean;
  inDone: boolean;
}

/** 여럿이 맡은 도면은 내 몫만 끝나도 내 화면에서는 '완료' 칸에 넣는다. */
function standingOf(mark: Mark, crew: CrewView): Standing {
  const { mine } = others;
  const state = mark.state || 'none';
  const share = crew.me || 'none';
  const finished = state === 'done' || state === 'basic';
  const doneMe = share === 'done' || (!crew.n && isMe(mark.done_by_user_id));
  // 내가 '기본'으로 한 도면은 다른 사람이 완료해도 내 '완료' 칸에 남는다.
  const mineToo = doneMe || isMe(mark.basic_by_user_id) || !mine;
  return {
    state,
    share,
    finished,
    doneMe,
    inNeed: state === 'need' && (share === 'held' || !mine),
    inDone: (finished && mineToo) || (state === 'need' && share === 'done'),
  };
}

function paintStanding(card: Card, mark: Mark, now: Standing): void {
  const flag = (name: string, on: boolean): void => card.setAttribute(name, on ? '1' : '0');
  card.setAttribute('data-state', now.state);
  flag('data-picked-me', now.share === 'held');
  flag('data-done-me', now.doneMe);
  card.setAttribute('data-picked-name', mark.picked_by_name || '');
  card.setAttribute('data-done-name', mark.done_by_name || '');
  flag('data-in-need', now.inNeed);
  flag('data-in-done', now.inDone);
  others.claim?.setMarkAttrs(card, mark);
  card.classList.toggle('is-mine', now.inNeed);
  card.classList.toggle('is-done', now.finished);
  card.classList.toggle('is-other', now.state === 'need' && others.mine && now.share === 'none');
}

export function applyMark(card: Card | null | undefined, mark: Mark | null | undefined): void {
  if (!card || !mark) return;
  const { board, crew } = others;
  const pane = board.paneOf(card) as HTMLElement;
  const before = shareOf(card);
  paintStanding(card, mark, standingOf(mark, crew?.setAttrs(card, mark) ?? {}));
  renderAct(card);
  bumpCounts(pane, before, shareOf(card));
  board.applyView(pane);
  document.dispatchEvent(new CustomEvent('foms:part-card-updated', { detail: { key: attr(card, 'data-key') } }));
}

/** 주문이 막혔으면 단추 자리에 까닭을 적고, `block` 이 없으면 단추를 되돌린다. */
export function setBlock(card: Card, block: Block | null | undefined): void {
  if (BLOCK_NAMES.every((name) => name === 'code' || attr(card, BLOCK_ATTR[name]) === (block?.[name] || ''))) return;
  const before = shareOf(card);
  for (const name of BLOCK_NAMES) {
    const text = block?.[name];
    if (text) card.setAttribute(BLOCK_ATTR[name], text);
    else card.removeAttribute(BLOCK_ATTR[name]);
  }
  const request = card.querySelector<HTMLElement>('[data-pp-req]');
  if (request) request.hidden = block?.kind === 'revise' || block?.code === 'NOT_IN_PRODUCTION';
  renderAct(card);
  bumpCounts(others.board.paneOf(card) as HTMLElement, before, shareOf(card));
}
