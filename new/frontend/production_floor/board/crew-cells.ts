/** 도면 카드의 시작 · 작업 중 · 완료 칸. 서버가 처음 그려 주는 칸과 짜임이 같아야 한다. */

import { attr, button, el } from '../lib/dom';
import { type CellOptions, type CrewView, finish, words } from '../lib/links';
import { raw } from '../lib/words';
import { heldButton } from './claim-cells';
import { heldNote } from './claim-dates';
import { BASIC, besideWork, crewOf, half, LABEL } from './crew-view';

const PRIMARY = 'foms-prod-home__btn foms-prod-home__btn--pri';
const PLAIN = 'foms-prod-home__btn pp-undo';

const doneByMe = (card: Element): boolean => attr(card, 'data-done-me') === '1';
const joined = (...parts: string[]): string => parts.filter(Boolean).join(' · ');

const basicNote = (card: Element, view: CrewView): string => (besideWork(card) && view.basic ? `${BASIC.word} ${view.basic}` : '');

/** 작업과 같이 남아 있는 '기본'을 누가 눌렀는지. */
function basicBy(name: string): HTMLElement {
  const note = el('small', 'pp-basicby', ` · ${BASIC.word} `);
  note.appendChild(raw(el('span', '', name)));
  return note;
}

/** `재단 완료 · 이름` 을 두 줄로 나눈다. 이름은 번역하지 않는다. */
function nameLine(text: string, basic?: string): HTMLElement {
  const cut = text.indexOf(' · ');
  if (cut <= 0) return el('span', '', text);
  const line = el('span', '', text.slice(0, cut));
  const name = text.slice(cut + 3);
  const who = raw(el('span', 'pp-who'));
  who.append(el('span', 'pp-sep', ' · '), words()?.name?.(name) ?? name);
  if (basic) who.appendChild(basicBy(basic));
  line.appendChild(who);
  return line;
}

function undoRow(state: string, text: string, basic?: string): HTMLElement {
  const row = el('div', `fph-wi pp-act pp-undo-row pp-st-${state} pp-only-done`);
  row.append(nameLine(text, basic), button(PLAIN, state === 'basic' ? BASIC.undo ?? '' : `${LABEL} 완료 취소`, 'undo'));
  return row;
}

const joinButton = (): HTMLElement => button(PRIMARY, `${LABEL} 같이\u00a0작업`, 'join');
const basicButton = (): HTMLElement => button('foms-prod-home__btn pp-pick-basic', BASIC.word ?? '', 'basic');

function startCells({ writable, mine, cut }: CellOptions): HTMLElement[] {
  if (!writable) return [];
  const start = button(`foms-prod-home__btn${mine ? ' foms-prod-home__btn--pri' : ''}${cut ? '' : ' pp-act'}`, `${LABEL} 시작`, 'take');
  if (!cut) return [start];
  const two = el('div', 'pp-two');
  two.append(basicButton(), start);
  return [two];
}

/** 내 몫만 끝나고 남이 아직 작업 중인 칸. */
function myShareDone(view: CrewView, writable: boolean): HTMLElement[] {
  const said = el('span', `fph-wi pp-act pp-st-need${writable ? ' pp-not-done' : ''}`, half(view) + (view.left ? ` · ${view.left} 작업 중` : ''));
  return writable ? [said, undoRow('done', half(view))] : [said];
}

/** 남이 작업 중인 칸. 재단은 남이 먼저 시작했어도 [기본]을 누를 수 있다. */
function takenByOther(card: Element, view: CrewView, head: string, writable: boolean): HTMLElement[] {
  const three = besideWork(card) && !view.basic && writable;
  const row = el('div', `pp-two pp-two--join${three ? ' is-three' : ''}`);
  row.appendChild(heldButton(card, head, 'pp-st-taken', joined(basicNote(card, view), heldNote(card))));
  if (three) row.appendChild(basicButton());
  row.appendChild(joinButton());
  return [row];
}

/** 반장과 관리자가 보는 작업 중 칸. [완료]는 남은 사람 몫까지 모두 끝낸다. */
function leadCells(card: Element, view: CrewView, head: string): HTMLElement[] {
  const own = doneByMe(card);
  const note = joined(half(view), basicNote(card, view), half(view) ? '' : heldNote(card));
  const cells: HTMLElement[] = [
    heldButton(card, head, `pp-st-need pp-not-need${own ? ' pp-not-done' : ''}`, note),
    button('fph-qr__done pp-act pp-fin pp-only-need', `${LABEL} 완료`, 'check'),
  ];
  return own ? [...cells, undoRow('done', half(view))] : cells;
}

function needCells(card: Element, view: CrewView, { writable, mine }: CellOptions): HTMLElement[] {
  const head = view.head || (mine ? '다른 사람 작업 중' : '작업 중');
  if (mine) return doneByMe(card) ? myShareDone(view, writable) : takenByOther(card, view, head, writable);
  return writable ? leadCells(card, view, head) : [el('span', 'fph-wi pp-act pp-st-need', head)];
}

/** 기본으로 처리한 재단 도면에 작업을 더할 수 있는 칸. 더할 수 없으면 null 이다. */
function basicAndJoin(card: Element, { writable, mine }: CellOptions, by: string): HTMLElement | null {
  if (!writable || !besideWork(card) || attr(card, 'data-pp-block') || (mine && doneByMe(card))) return null;
  if (!mine) {
    const row = undoRow('basic', `${BASIC.word}${by ? ` · ${by}` : ''}`);
    row.classList.remove('pp-only-done');
    const pair = el('span', 'pp-pair');
    pair.append(row.lastElementChild as Element, button(PLAIN, '같이\u00a0작업', 'join'));
    row.appendChild(pair);
    return row;
  }
  const two = el('div', 'pp-two pp-two--join');
  const cell = el('span', 'fph-wi pp-act pp-held pp-st-basic');
  const who = el('span', 'pp-held__who');
  who.appendChild(el('b', '', BASIC.word));
  if (by) who.appendChild(el('small', '', by));
  cell.appendChild(who);
  two.append(cell, joinButton());
  return two;
}

function doneCells(card: Element, state: string, canUndo: boolean, word: string, basic?: string): HTMLElement[] {
  const cls = `fph-wi pp-act pp-st-${state}`;
  if (canUndo) {
    const said = el('span', `${cls} pp-not-done`, word);
    if (basic) said.appendChild(basicBy(basic));
    return [said, undoRow(state, word, basic)];
  }
  // 남이 끝낸 재단은 두 줄짜리 상자로 보인다.
  const inBox = state === 'done' && !doneByMe(card) && besideWork(card);
  const said = el('span', inBox ? `${cls} pp-donebox` : cls, inBox ? '' : word);
  if (inBox) said.appendChild(nameLine(word, basic));
  else if (basic) said.appendChild(basicBy(basic));
  return [said];
}

function drawFinished(card: HTMLElement, box: Element, options: CellOptions, state: string, view: CrewView): void {
  const isDone = state === 'done';
  const by = (isDone && view.done) || attr(card, 'data-done-name');
  const both = isDone ? null : basicAndJoin(card, options, by);
  if (both) {
    box.appendChild(both);
    return;
  }
  const canUndo = options.writable && (!options.mine || doneByMe(card));
  const word = (isDone ? `${LABEL} 완료` : `${BASIC.word}`) + (by ? ` · ${by}` : '');
  const last = isDone && attr(card, 'data-pp-finish') ? finish() : null;
  if (last) last.row(card, box, canUndo, word, LABEL);
  else box.append(...doneCells(card, state, canUndo, word, isDone ? view.basic : ''));
}

/** 카드의 단추 칸을 그린다. 여기서 그릴 상태가 아니면 false 를 준다. */
export function drawCell(card: HTMLElement, box: Element, options: CellOptions): boolean {
  const state = attr(card, 'data-state');
  const view = crewOf(card);
  const isOpen = state === 'none' || state === 'need';
  const again = attr(card, 'data-pp-restart');
  if (again && options.writable && isOpen && (view.me || 'none') === 'none') {
    box.appendChild(button(`${PRIMARY} pp-act pp-restart`, again, state === 'need' ? 'join' : 'take'));
  } else if (isOpen) {
    box.append(...(state === 'none' ? startCells(options) : needCells(card, view, options)));
  } else if (state === 'done' || state === 'basic') {
    drawFinished(card, box, options, state, view);
  } else {
    return false;
  }
  return true;
}
