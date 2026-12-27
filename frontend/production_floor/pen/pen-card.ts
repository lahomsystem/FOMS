/** 저장하거나 지운 기록을 도면 카드에 적는다. 크게 보기는 카드에 적힌 것을 보고 그린다. */
import { attr } from '../lib/dom';
import { cards } from '../lib/links';
import type { Note } from './pen-send';

const TAG = '생산 기록';
/** 읽어 주는 이름 뒤에 붙는 글. */
const SPOKEN = ` · ${TAG}`;

const valuesOf = ({ id, version, by, at, view_url: url }: Note): [string, unknown][] => [
  ['data-note-id', id], ['data-note-v', version], ['data-note-by', by], ['data-note-at', at], ['data-note-url', url]];

function writeTag(card: Element, noted: boolean): void {
  const opener = card.querySelector('[data-pp-open]');
  if (!opener) return;
  const label = attr(opener, 'aria-label').replace(SPOKEN, '');
  opener.setAttribute('aria-label', noted ? label + SPOKEN : label);
  const old = opener.querySelector('[data-pp-ptag]');
  if (!noted) {
    old?.remove();
  } else if (!old) {
    const tag = document.createElement('span');
    tag.className = 'pp-ptag';
    tag.setAttribute('data-pp-ptag', '');
    tag.textContent = TAG;
    opener.appendChild(tag);
  }
}

/** 같은 도면이 여러 판에 있으면 모두 고친다. */
export function markCards(card: HTMLElement, note: Note | null): void {
  const same = cards()?.find(attr(card, 'data-order-id'), attr(card, 'data-key')) ?? [];
  for (const each of new Set([...same, card])) {
    for (const [name, value] of valuesOf(note ?? {})) {
      if (note) each.setAttribute(name, String(value ?? ''));
      else each.removeAttribute(name);
    }
    writeTag(each, note !== null);
  }
}
