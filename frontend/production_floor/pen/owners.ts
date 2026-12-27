/** 크게 보기 머리 줄에서 누구의 생산 기록을 볼지 고르고, 도면팀에 보내는 수정 요청에 내 기록을 붙인다. */

import { offer } from '../../shell/hub';
import { cardOf } from '../actions/rq-image';
import { attr, button } from '../lib/dom';
import { root } from '../lib/home';
import { board } from '../lib/links';
import { type PenOwners, type RequestSheet, type RequestState, type Shown, partRequest } from '../lib/pen-links';
import { type Note, done, hasMine, me, noteOf, shownNotes, signOf } from './owners-notes';

type Card = HTMLElement;

/** 처음 띄울 그림. 기록부터 보는 사람에게는 내 기록, 없으면 가장 늦은 기록을 띄운다. */
function first(card: Card | undefined, settings: Record<string, unknown>): Shown {
  if (!card || !settings.first) return 'orig';
  const notes = shownNotes(card);
  const note = noteOf(notes, me()) ?? notes[0];
  return note ? String(note.owner_id) : 'orig';
}

const src = (card: Card, show: Shown): string => noteOf(shownNotes(card), show)?.view_url ?? attr(card, 'data-view-url');

function choice(show: Shown, text: string, on: boolean): HTMLButtonElement {
  const node = button('', text);
  node.setAttribute('data-pp-show', show);
  node.setAttribute('aria-pressed', String(on));
  // 사람 이름은 영어 화면에서도 그대로 둔다.
  if (show !== 'orig') node.setAttribute('translate', 'no');
  return node;
}

function drawChoices(bar: Element, notes: Note[], shown: Note | undefined): void {
  const box = bar.querySelector<HTMLElement>('[data-pp-pshow]');
  if (!box) return;
  box.textContent = '';
  box.append(choice('orig', '원본', !shown), ...notes.map((note) => choice(String(note.owner_id), note.by || '', note === shown)));
  box.hidden = !notes.length;
}

/** 기록이 하나도 없는 장은 크게 보기가 적어 둔 글을 그대로 둔다. */
function drawWriter(bar: Element, notes: Note[], shown: Note | undefined): void {
  const writer = bar.querySelector<HTMLElement>('[data-pp-pmeta]');
  if (!writer || !notes.length) return;
  writer.hidden = !shown;
  if (!shown) return;
  writer.classList.remove('is-old');
  writer.setAttribute('translate', 'no');
  writer.textContent = signOf(shown);
}

/** [도면팀에 수정 요청]은 내 기록을 보고 있고 그 도면을 요청할 수 있을 때만 보인다. */
function canSendMine(card: Card, shown: Note | undefined): boolean {
  const mark = card.querySelector<HTMLElement>('[data-pp-req]');
  return !!shown && String(shown.owner_id) === me() && !!mark && !mark.hidden;
}

function render(bar: Element, card: Card, show: Shown, isImage: boolean): void {
  const notes = shownNotes(card);
  const shown = noteOf(notes, show);
  drawChoices(bar, notes, shown);
  drawWriter(bar, notes, shown);
  const write = bar.querySelector<HTMLElement>('[data-pp-pen-open]');
  if (write) {
    write.hidden = !isImage;
    write.textContent = hasMine(card) ? '내 기록 고치기' : '내 기록 쓰기';
  }
  const request = bar.querySelector<HTMLElement>('[data-pp-note-req]');
  if (request) request.hidden = !(isImage && canSendMine(card, shown));
}

/** 그 도면에 붙여 보낼 내 기록. 위쪽 [도면팀에 수정 요청]으로 연 창에서만 붙인다. */
function attachedNote(request: RequestState, sheet: RequestSheet): Note | undefined {
  if (!request.opener.hasAttribute('data-pp-note-req')) return undefined;
  const card = cardOf(request, sheet);
  const mine = card ? noteOf(shownNotes(card), me()) : undefined;
  return Number(mine?.id) > 0 ? mine : undefined;
}

/** 고른 도면 가운데 내 기록을 붙일 도면. */
function attached(request: RequestState): { no: RequestSheet['no']; note: Note } | null {
  for (const sheet of request.opts.filter(({ no }) => request.picked[no])) {
    const note = attachedNote(request, sheet);
    if (note) return { no: sheet.no, note };
  }
  return null;
}

const penUrl = (request: RequestState, sheet: RequestSheet): string => attachedNote(request, sheet)?.view_url ?? '';

function penNote(request: RequestState): { pen_note?: { note_id: number } } {
  const found = attached(request);
  return found ? { pen_note: { note_id: Number(found.note.id) } } : {};
}

/** 요청 창에 내 펜 기록이 함께 간다고 적는다. */
function drawAttached(): void {
  const line = root.querySelector<HTMLElement>('[data-pp-rq-pen]');
  if (!line) return;
  const request = partRequest()?.state();
  const found = request ? attached(request) : null;
  line.hidden = !found;
  const text = line.querySelector('[data-pp-rq-pen-cap]');
  if (found && text) text.textContent = `펜 기록 붙음 · 도면 ${found.no} · ${signOf(found.note)}`;
}

/** 그사이 도면이 막혀 요청할 수 없게 됐으면 열지 않고 단추를 숨긴다. */
function openRequest(opener: HTMLElement): void {
  const mark = board()?.current()?.querySelector<HTMLElement>('[data-pp-req]');
  const request = partRequest();
  if (mark && !mark.hidden && request) request.open(mark, opener);
  else opener.hidden = true;
  drawAttached();
}

export function startOwners(): void {
  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const opener = target.closest<HTMLElement>('[data-pp-note-req]');
    if (opener) openRequest(opener);
    // 같은 누르기를 듣는 도면 요청 스크립트가 창을 다 그린 뒤에 적는다.
    else if (target.closest('[data-pp-v-req], [data-pp-rq-no]')) void Promise.resolve().then(drawAttached);
  });
  offer<PenOwners>('FomsPenOwners', { first, src, render, done, penNote, penUrl });
}
