/** 도면 카드의 단추 칸과 담당 표시. 그리기만 하고 저장하지 않는다. */

import { attr, button, el } from '../lib/dom';
import { type CellOptions, type Mark, cards, crew } from '../lib/links';
import { type Block, blockButton, blockOf, lockedButton, partNow } from './claim-block';
import { handedText, heldNote, sinceText } from './claim-dates';

/** 남이 작업 중인 칸. 누르면 담당 바꾸기 창이 열린다. `small` 이 없으면 언제부터인지를 적는다. */
export function heldButton(card: Element, head: string, cls: string, small?: string | null): HTMLButtonElement {
  const node = button(`fph-wi pp-act ${cls} pp-held`, '', 'held');
  const note = small || heldNote(card);
  node.setAttribute('aria-label', head + (note ? ` · ${note}` : ''));
  const who = el('span', 'pp-held__who');
  who.appendChild(el('b', '', head));
  if (note) who.appendChild(el('small', '', note));
  const arrow = el('span', 'pp-held__go', '›');
  arrow.setAttribute('aria-hidden', 'true');
  node.append(who, arrow);
  return node;
}

/** 작업 시트에서 완료로 체크한 카드. */
function doneOnSheet(card: Element): HTMLElement {
  const node = lockedButton(card, 'pp-st-done pp-hand', attr(card, 'data-pp-hand-why'));
  node.append(el('span', '', attr(card, 'data-pp-hand')), el('small', '', '작업 시트에서 완료'));
  return node;
}

/** 내가 작업 중인 카드의 [시작 취소] [완료]. */
function myButtons(card: Element, label: string, block: Block | null): HTMLElement {
  const pair = el('div', 'pp-two is-mine');
  pair.append(
    button('foms-prod-home__btn pp-release', `${label} 시작\u00a0취소`, 'release'),
    block ? blockButton(card, block) : button('fph-qr__done pp-act pp-fin is-pair', `${label} 완료`, 'done'),
  );
  return pair;
}

const isMine = (card: Element): boolean => attr(card, 'data-picked-me') === '1';

function needCell(card: Element, label: string, block: Block | null): HTMLElement | null {
  if (isMine(card)) return myButtons(card, label, block);
  // 내 몫만 끝낸 카드는 막혀 있어도 같이 작업하는 사람 칸이 그린다.
  return block && attr(card, 'data-done-me') !== '1' ? blockButton(card, block) : null;
}

function cellOf(card: Element, { writable, mine, label }: CellOptions): HTMLElement | null {
  const state = attr(card, 'data-state');
  if (state === 'hand') return doneOnSheet(card);
  if (!writable) return null;
  const block = blockOf(card);
  if (block && (block.all || state === 'none')) return blockButton(card, block);
  return state === 'need' && mine ? needCell(card, label, block) : null;
}

/** 여기서 그릴 칸이면 그려 넣고 true 를 준다. 나머지 칸은 같이 작업하는 사람 칸(crew)이 그린다. */
export function drawSpecial(card: Element, box: Element, options: CellOptions): boolean {
  const cell = cellOf(card, options);
  if (cell) box.appendChild(cell);
  return cell !== null;
}

function tagOf(card: HTMLElement): HTMLElement {
  const from = attr(card, 'data-handed-from');
  const since = from ? '' : sinceText(attr(card, 'data-picked-day'));
  const together = crew()?.of(card).tag || '';
  const tag = el('span', 'pp-tag', `내 작업${together ? ` · ${together}` : ''}`);
  tag.setAttribute('data-pp-tag', '');
  // 좁은 화면에서는 끝이 잘리므로 다 적은 글을 따로 읽어 준다.
  const handed = handedText(from, attr(card, 'data-handed-at'));
  tag.setAttribute('aria-label', ['내 작업', together, since, handed].filter(Boolean).join(' · '));
  if (since) tag.append(' · ', el('span', 'is-old', since));
  if (from) tag.append(' · ', el('span', 'is-chg', `${from}에서 바뀜`));
  return tag;
}

/** 다른 파트 줄 끝에 '내 작업' 꼬리를 붙이거나 뗀다. */
export function drawTag(card: HTMLElement, writable: boolean): void {
  const line = card.querySelector('.pp-by');
  if (!line) return;
  line.querySelector('[data-pp-tag]')?.remove();
  const mine = writable && attr(card, 'data-state') === 'need' && isMine(card);
  line.classList.toggle('has-tag', mine);
  if (mine) line.appendChild(tagOf(card));
}

/** 서버에서 받은 담당 표시를 카드에 적는다. */
export function setMarkAttrs(card: Element, mark: Mark): void {
  card.setAttribute('data-picked-id', String(mark.picked_by_user_id ?? ''));
  card.setAttribute('data-picked-day', mark.picked_day || '');
  card.setAttribute('data-picked-at', mark.picked_at || '');
  card.setAttribute('data-handed-from', mark.handed_from_name || '');
  card.setAttribute('data-handed-at', mark.handed_at || '');
}

/** 검수 판에서 다른 파트의 상태가 바뀐 카드를 다시 그린다. 앞 파트가 모두 끝났으면 막힌 칸이 열린다. */
export function recheck(card: HTMLElement): void {
  if (partNow() === 'inspect') cards()?.render(card);
}
