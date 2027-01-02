/** 크게 보기를 지금 장으로 그린다. */

import { attr, el } from '../lib/dom';
import { cfg } from '../lib/home';
import { type Swipe, swipe, words } from '../lib/links';
import { penOwners } from '../lib/pen-links';
import { raw } from '../lib/words';
import { paneOf } from './viewer-pane';
import { clearBroken, hasNote, hasNotePicture, inViewer, isWriting, picture, shownCard, srcOf, state, viewer } from './viewer-state';

const OLD_NOTE_TEXT = "도면이 바뀌었어요 · 앞 기록은 주문 첨부 '생산'에 있어요";
/** 카드가 칸에 따라 단추를 숨기는 데 쓰는 이름. 크게 보기에서는 늘 보여야 해서 뗀다. */
const CARD_ONLY = ['pp-only-need', 'pp-only-done', 'pp-not-need', 'pp-not-done', 'pp-act', 'pp-undo-row'];

const bar = inViewer('[data-pp-pbar]');

/** 옆으로 넘기기는 도면 판과 늘 함께 실린다. */
export const pages = (): Swipe => swipe() as Swipe;

const textIn = (card: Element, selector: string): string => (card.querySelector(selector)?.textContent ?? '').replace(/\s+/g, ' ').trim();

/** 누가 완료했는지 · 누가 기본으로 했는지 적은 줄. 크게 보기에서는 단추 앞에 보인다. */
function doneLine(card: Element): Element | null {
  const row = card.querySelector('[data-pp-actbox] .pp-undo-row');
  const status = attr(card, 'data-state');
  if (row && status === 'done' && !card.closest('.pp-grid')?.classList.contains('is-need')) return row;
  if (status !== 'basic' || (attr(card, 'data-part') || cfg.part) !== 'cut') return null;
  return row ?? card.querySelector('[data-pp-actbox] .pp-held');
}

function actionsOf(card: Element, line: Element | null): Element[] {
  const buttons = Array.from(card.querySelectorAll('[data-pp-actbox] [data-pp-act]'));
  if (buttons.length) return line ? [line, ...buttons] : buttons;
  const badge = card.querySelector('[data-pp-actbox] .fph-wi:not(.pp-only-need):not(.pp-only-done)');
  return badge ? [badge] : [];
}

/** 카드 단추를 베껴 놓는다. 누르면 카드의 진짜 단추가 눌린다. */
function drawActions(card: Element): void {
  const box = inViewer('[data-pp-v-act]');
  box.textContent = '';
  const line = doneLine(card);
  for (const node of actionsOf(card, line)) {
    const copy = node.cloneNode(true) as Element;
    copy.classList.remove(...CARD_ONLY);
    if (node === line) copy.querySelectorAll('button').forEach((button) => button.remove());
    if (copy.hasAttribute('data-pp-act')) {
      copy.setAttribute('data-pp-proxy', attr(copy, 'data-pp-act'));
      copy.removeAttribute('data-pp-act');
    }
    box.append(copy);
  }
}

/** 지금 고객의 장만 고르는 단추. 생산 기록이 있는 장에는 점을 찍는다. */
function drawSheets(): void {
  const box = bar.querySelector('[data-pp-sheets]') as Element;
  box.textContent = '';
  for (const { card, i } of pages().sheets(state.list, state.index)) {
    const name = `도면 ${card.getAttribute('data-no')}`;
    const pick = el('button', null, name);
    pick.type = 'button';
    pick.setAttribute('data-pp-sheet', String(i));
    pick.setAttribute('aria-pressed', String(i === state.index));
    pick.setAttribute('aria-label', name + (hasNote(card) ? ' · 생산 기록' : ''));
    if (hasNote(card)) pick.append(noteDot());
    box.append(pick);
  }
}

function noteDot(): HTMLElement {
  const dot = el('i', 'pp-pdot');
  dot.setAttribute('aria-hidden', 'true');
  return dot;
}

/** 누가 언제 쓴 기록인지. 도면이 바뀌어 앞 기록만 남았으면 그렇다고 알린다. */
function drawWriter(card: Element): void {
  const writer = bar.querySelector<HTMLElement>('[data-pp-pmeta]') as HTMLElement;
  const note = hasNote(card);
  const old = !note && attr(card, 'data-note-old') === '1';
  writer.hidden = !note && !old;
  writer.classList.toggle('is-old', old);
  if (words()?.on?.()) {
    if (note) writer.setAttribute('translate', 'no');
    else writer.removeAttribute('translate');
  }
  if (note) writer.textContent = `${attr(card, 'data-note-by')} ${attr(card, 'data-note-at')}`.trim();
  else writer.textContent = old ? OLD_NOTE_TEXT : '';
}

function drawBar(card: HTMLElement, isImage: boolean): void {
  drawSheets();
  drawWriter(card);
  (bar.querySelector('[data-pp-pshow]') as HTMLElement).hidden = !hasNotePicture(card);
  for (const button of bar.querySelectorAll('[data-pp-show]')) {
    button.setAttribute('aria-pressed', String(button.getAttribute('data-pp-show') === state.show));
  }
  const owners = penOwners();
  if (owners) return owners.render(bar, card, state.show, isImage);
  const write = bar.querySelector<HTMLElement>('[data-pp-pen-open]');
  if (!write) return;
  write.hidden = !isImage;
  write.textContent = hasNote(card) ? '기록 고치기' : '기록 쓰기';
}

/** 하루치 판에만 '출고'를 붙인다. 여러 날을 묶은 판은 판 이름 그대로다. */
function dayText(pane: Element): string {
  const day = (pane.querySelector('.pp-head .fph-pane__h')?.firstChild?.textContent ?? '').trim();
  if (!day) return '';
  return ` · ${day}${/^\d{4}-\d{2}-\d{2}$/.test(attr(pane, 'data-pp-pane')) ? ' 출고' : ''}`;
}

function drawTitle(card: Element): void {
  const item = textIn(card, '.pp-item');
  const day = dayText(paneOf(card) as Element);
  const line = inViewer('[data-pp-v-sub]');
  raw(inViewer('[data-pp-v-title]')).textContent = `${textIn(card, '.fph-dr__nm b')} ${textIn(card, '.fph-dr__nm small')}`;
  if (words()?.on?.()) {
    line.textContent = day;
    line.prepend(raw(el('span', null, item)));
  } else {
    line.textContent = item + day;
  }
}

function drawPicture(card: HTMLElement, isImage: boolean): void {
  clearBroken(picture);
  picture.hidden = !isImage;
  if (isImage) {
    picture.src = srcOf(card, state.show);
    pages().soon(card);
  }
  inViewer('[data-pp-v-zoom]').setAttribute('aria-label', isImage ? '손가락으로 크게 보기' : '파일 열기');
}

function drawFoot(card: Element): void {
  inViewer('[data-pp-v-page]').textContent = `${state.index + 1} / ${state.list.length}`;
  const people = inViewer('[data-pp-v-by]');
  people.textContent = '';
  card.querySelector('.pp-by')?.childNodes.forEach((node) => people.append(node.cloneNode(true)));
  for (const button of viewer?.querySelectorAll<HTMLButtonElement>('[data-pp-v-step]') ?? []) {
    const next = state.index + Number(button.getAttribute('data-pp-v-step'));
    button.disabled = next < 0 || next >= state.list.length;
  }
}

/** [도면 수정 요청]은 카드가 요청을 받는 장일 때만 보인다. */
function drawRequest(card: Element): void {
  const request = inViewer('[data-pp-v-req]');
  if (!request) return;
  const mark = card.querySelector<HTMLElement>('[data-pp-req]');
  request.hidden = !mark || mark.hidden;
}

export function render(): void {
  const card = shownCard();
  if (!card || !viewer || isWriting()) return;
  const isImage = card.querySelector('[data-pp-open]') !== null;
  drawTitle(card);
  drawFoot(card);
  drawPicture(card, isImage);
  drawActions(card);
  drawRequest(card);
  if (bar) drawBar(card, isImage);
}
