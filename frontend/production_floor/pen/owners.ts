/** 크게 보기 머리 줄에서 누구의 생산 기록을 볼지 고르고, 도면팀에 보내는 수정 요청에 내 기록을 붙인다. */

import { offer } from '../../shell/hub';
import { cardOf } from '../actions/rq-image';
import { attr, button, el } from '../lib/dom';
import { root } from '../lib/home';
import { board } from '../lib/links';
import { type PenOwners, type RequestSheet, type RequestState, type Shown, partRequest } from '../lib/pen-links';
import { type Note, done, hasMine, me, noteOf, oldKey, oldNotes, oldOf, shownNotes, signOf } from './owners-notes';

type Card = HTMLElement;

/** 처음 띄울 그림. 기록부터 보는 사람에게는 내 기록, 없으면 가장 늦은 기록을 띄운다. */
function first(card: Card | undefined, settings: Record<string, unknown>): Shown {
  if (!card || !settings.first) return 'orig';
  const notes = shownNotes(card);
  const note = noteOf(notes, me()) ?? notes[0];
  return note ? String(note.owner_id) : 'orig';
}

const FILE = '/api/files/view/';

/** 펜을 합친 그림은 원본 크기라 무겁다. 같은 그림을 긴 쪽 1,920 으로 줄여 주는 주소를 쓴다. */
const light = (card: Card, url: string): string => (url.startsWith(FILE)
  ? `/erp/production/parts/thumb/${attr(card, 'data-order-id')}?note=${encodeURIComponent(url.slice(FILE.length))}`
  : url);

function src(card: Card, show: Shown): string {
  const note = noteOf(shownNotes(card), show) ?? oldOf(oldNotes(card), show);
  return note?.view_url ? light(card, note.view_url) : attr(card, 'data-big-url') || attr(card, 'data-view-url');
}

/** 머리 줄에 보일 기록과 지금 띄운 기록. 원본을 띄웠으면 `shown` 도 `past` 도 없다. */
interface Picked {
  notes: Note[];
  shown: Note | undefined;
  /** 도면이 바뀌기 전에 쓴 기록. */
  olds: Note[];
  past: Note | undefined;
}

/** 지금 도면이 그림이 아니면 띄울 자리가 없어 이전 기록을 고르지 못한다. */
function pickedOf(card: Card, show: Shown, isImage: boolean): Picked {
  const notes = shownNotes(card);
  const olds = isImage ? oldNotes(card) : [];
  return { notes, shown: noteOf(notes, show), olds, past: oldOf(olds, show) };
}

function choice(show: Shown, text: string, on: boolean): HTMLButtonElement {
  const node = button('', text);
  node.setAttribute('data-pp-show', show);
  node.setAttribute('aria-pressed', String(on));
  // 사람 이름은 영어 화면에서도 그대로 둔다.
  if (show !== 'orig') node.setAttribute('translate', 'no');
  return node;
}

/** 사람 이름은 영어 화면에서도 그대로 둔다. */
function nameText(text: string): HTMLElement {
  const name = el('span', null, text);
  name.setAttribute('translate', 'no');
  return name;
}

/** 같은 사람의 이전 기록이 여럿이면 쓴 때까지 적어 가른다. */
function oldChoice(note: Note, olds: Note[], on: boolean): HTMLButtonElement {
  const node = choice(oldKey(note), '이전', on);
  node.removeAttribute('translate');
  const many = olds.filter((one) => one.owner_id === note.owner_id).length > 1;
  node.append(nameText(` ${many ? signOf(note) : note.by || ''}`));
  return node;
}

function drawChoices(bar: Element, { notes, shown, olds, past }: Picked): void {
  const box = bar.querySelector<HTMLElement>('[data-pp-pshow]');
  if (!box) return;
  // 30초마다 다시 그려도 옆으로 밀어 둔 자리를 지킨다.
  const { scrollLeft } = box;
  box.textContent = '';
  box.append(choice('orig', '원본', !shown && !past));
  box.append(...notes.map((note) => choice(String(note.owner_id), note.by || '', note === shown)));
  box.append(...olds.map((note) => oldChoice(note, olds, note === past)));
  box.hidden = !notes.length && !olds.length;
  box.scrollLeft = scrollLeft;
}

/** 지금 도면으로 알고 만들지 않게, 바뀌기 전 도면이라고 눈에 띄게 적는다. */
function drawPastWriter(writer: HTMLElement, past: Note): void {
  writer.hidden = false;
  writer.classList.add('is-old');
  writer.removeAttribute('translate');
  writer.textContent = '바뀌기 전 도면';
  writer.append(nameText(` · ${signOf(past)}`));
}

/** 기록이 하나도 없는 장은 크게 보기가 적어 둔 글을 그대로 둔다. */
function drawWriter(bar: Element, { notes, shown, olds, past }: Picked): void {
  const writer = bar.querySelector<HTMLElement>('[data-pp-pmeta]');
  if (!writer) return;
  if (past) return drawPastWriter(writer, past);
  if (!notes.length) {
    if (olds.length) writer.textContent = '도면이 바뀌었어요 · 앞 기록은 [이전] 단추로 보세요';
    return;
  }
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
  const picked = pickedOf(card, show, isImage);
  drawChoices(bar, picked);
  drawWriter(bar, picked);
  const write = bar.querySelector<HTMLElement>('[data-pp-pen-open]');
  if (write) {
    write.hidden = !isImage;
    write.textContent = hasMine(card) ? '내 기록 고치기' : '내 기록 쓰기';
  }
  const request = bar.querySelector<HTMLElement>('[data-pp-note-req]');
  if (request) request.hidden = !(isImage && canSendMine(card, picked.shown));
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
