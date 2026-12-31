/** 카드에 적힌 사람마다의 생산 기록을 읽고 고친다. */

import { attr, el, safeJsonParse } from '../lib/dom';
import { cfg } from '../lib/home';
import { cards } from '../lib/links';
import type { Shown } from '../lib/pen-links';

type Card = HTMLElement;

/** 서버가 카드에 적어 둔 기록 하나. 늦게 저장한 것부터 온다. */
export interface Note {
  id: number | null;
  owner_id: number | string;
  version: number;
  by?: string | null;
  at?: string | null;
  /** 기록을 합친 그림. 주문 첨부에서 지워졌으면 비어 있다. */
  view_url?: string | null;
}

const TAG = '생산 기록';

export const me = (): string => String(cfg.me_id);

const notesOf = (card: Card): Note[] => safeJsonParse<Note[]>(attr(card, 'data-notes'), []);

/** 도면이 바뀌기 전에 쓴 기록. 기록부터 보는 사람에게도 먼저 띄우지 않는다. */
export const oldNotes = (card: Card): Note[] => safeJsonParse<Note[]>(attr(card, 'data-notes-old'), []).filter((note) => note.view_url);

/** 사람 번호와 겹치지 않게 이전 기록은 기록 번호로 고른다. */
export const oldKey = (note: Note): Shown => `old:${note.id}`;

export const oldOf = (notes: Note[], show: Shown): Note | undefined => notes.find((note) => oldKey(note) === show);

/** 합친 그림이 지워진 기록은 볼 수 없으므로 뺀다. */
export const shownNotes = (card: Card): Note[] => notesOf(card).filter((note) => note.view_url);

export const noteOf = (notes: Note[], owner: Shown): Note | undefined => notes.find((note) => String(note.owner_id) === owner);

export const hasMine = (card: Card): boolean => !!noteOf(notesOf(card), me());

/** 이름과 때를 한 줄로 적는다. */
export const signOf = ({ by, at }: Note): string => `${by || ''} ${at || ''}`.trim();

/** 같은 도면이 여러 칸에 있으면 그 카드를 모두 고친다. */
function sameCards(card: Card): Card[] {
  const found = cards()?.find(attr(card, 'data-order-id'), attr(card, 'data-key')) ?? [];
  return found.includes(card) ? found : [...found, card];
}

/** 카드에 '생산 기록' 딱지를 단다. 이미 있으면 그대로 둔다. */
function addTag(card: Card): void {
  const picture = card.querySelector('[data-pp-open]');
  if (!picture || picture.querySelector('[data-pp-ptag]')) return;
  picture.setAttribute('aria-label', `${attr(picture, 'aria-label').replace(` · ${TAG}`, '')} · ${TAG}`);
  const tag = el('span', 'pp-ptag');
  tag.setAttribute('data-pp-ptag', '');
  tag.textContent = TAG;
  picture.append(tag);
}

/** 장 묶음의 점과 카드 딱지는 이 값을 보고 '기록 있음'을 안다. */
function markNote(card: Card, { id, version, by, at, view_url: url }: Note): void {
  const values = { 'data-note-id': id, 'data-note-v': version, 'data-note-by': by, 'data-note-at': at, 'data-note-url': url };
  for (const [name, value] of Object.entries(values)) card.setAttribute(name, String(value ?? ''));
  addTag(card);
}

/** 쓰기 화면이 카드에 적어 둔 내 새 기록. */
const savedNote = (card: Card): Note => ({
  id: Number(attr(card, 'data-note-id')) || null,
  owner_id: Number(me()),
  version: Number(attr(card, 'data-note-v')) || 0,
  by: attr(card, 'data-note-by'),
  at: attr(card, 'data-note-at'),
  view_url: attr(card, 'data-note-url'),
});

/** 쓰기 화면을 닫은 뒤 띄울 그림을 정한다. `show` 는 저장했으면 'note', 다 지웠으면 'orig', 취소했으면 null 이다. */
export function done(card: Card, show: Shown | null, before: Shown): Shown {
  const others = notesOf(card).filter((note) => String(note.owner_id) !== me());
  const written = card.hasAttribute('data-note-v');
  if (show === 'note' && written) {
    const notes = JSON.stringify([savedNote(card), ...others]);
    for (const one of sameCards(card)) one.setAttribute('data-notes', notes);
    return me();
  }
  if (show === 'orig' && !written) {
    // 내 것을 다 지워도 다른 사람의 기록이 있으면 점과 딱지는 남아야 한다.
    const [latest] = others;
    for (const one of sameCards(card)) {
      one.setAttribute('data-notes', JSON.stringify(others));
      if (latest) markNote(one, latest);
    }
    return 'orig';
  }
  return noteOf(shownNotes(card), me()) ? me() : show || before;
}
