/** AS 줄의 메모를 적는 창. */
import { html, setHtml } from '../../shell/html';
import { toast } from '../../shell/shared-scripts';
import type { Presses } from '../lib/listen';
import { listenOnDocument, pressFirst } from '../lib/listen';
import { moveRow, openMap, sortFast } from './order';
import { saveShipment } from './save';

interface Choice {
  label?: string;
  text?: string;
}

interface Note {
  modal: HTMLElement;
  title: HTMLElement;
  text: HTMLTextAreaElement;
  picks: HTMLElement;
}

let note: Note | null = null;
/** 지금 메모를 적는 줄의 단추. 창이 닫혀 있으면 비어 있다. */
let current: HTMLElement | null = null;

function choicesOf(button: HTMLElement): Choice[] {
  try {
    const choices = JSON.parse(button.getAttribute('data-as-note-choices') || '[]') as (Choice | null)[] | null;
    return (choices ?? []).filter((choice): choice is Choice => Boolean(choice?.text));
  } catch {
    return [];
  }
}

function buildModal(): Note {
  const modal = document.createElement('div');
  modal.className = 'ship-as-modal';
  modal.hidden = true;
  setHtml(modal, html`
    <div class="ship-as-modal__back" data-as-note-close></div>
    <div class="ship-as-modal__box" role="dialog" aria-modal="true" aria-labelledby="ship-as-modal-title">
    <div class="ship-as-modal__head"><strong id="ship-as-modal-title" class="ship-as-modal__title"></strong>
    <button type="button" class="ship-as-modal__x" data-as-note-close aria-label="닫기">✕</button></div>
    <textarea class="ship-as-modal__text" rows="4" maxlength="2000" placeholder="AS 내용" aria-label="AS 내용"></textarea>
    <div class="ship-as-modal__picks"></div>
    <div class="ship-as-modal__foot"><button type="button" class="ship-as-modal__save" data-as-note-save>저장</button></div>
    </div>
  `);
  document.body.append(modal);
  const part = <T extends HTMLElement>(name: string): T => modal.querySelector<T>(`.ship-as-modal__${name}`) as T;
  return { modal, title: part('title'), text: part('text'), picks: part('picks') };
}

function openNote(button: HTMLElement): void {
  if (!note?.modal.isConnected) note = buildModal();
  current = button;
  note.title.textContent = button.getAttribute('data-customer') || 'AS 내용';
  note.text.value = button.getAttribute('data-as-note-text') ?? '';
  const choices = choicesOf(button);
  setHtml(note.picks, html`${choices.map(({ label, text }) => html`
    <button type="button" class="ship-as-modal__pick" data-as-note-pick="" data-text="${text}">
    <span class="ship-as-modal__pick-lbl">${label}</span><span class="ship-as-modal__pick-text">${text}</span></button>
  `)}`);
  note.picks.hidden = !choices.length;
  note.modal.hidden = false;
  note.text.focus();
}

function closeNote(): void {
  if (note) note.modal.hidden = true;
  current = null;
}

async function saveNote(saveButton: HTMLButtonElement): Promise<void> {
  if (!note || !current) return;
  const button = current;
  const text = note.text.value.trim();
  saveButton.disabled = true;
  const failure = await saveShipment(button.getAttribute('data-order-id') ?? '', { as_note: text });
  saveButton.disabled = false;
  if (failure) {
    toast(failure);
    return;
  }
  button.setAttribute('data-as-note-text', text);
  button.textContent = text || '입력';
  button.classList.toggle('has-text', Boolean(text));
  closeNote();
}

/** 고른 글을 이미 적은 글 다음 줄에 붙인다. */
function addPick(pick: HTMLElement): void {
  if (!note) return;
  const written = note.text.value.trimEnd();
  const picked = pick.dataset.text ?? '';
  note.text.value = written ? `${written}\n${picked}` : picked;
  note.text.focus();
}

const PRESSED: Presses = {
  '[data-as-note-close]': closeNote,
  '[data-as-note-save]': (button) => void saveNote(button),
  '[data-as-note-pick]': addPick,
  '[data-as-seq-move]': moveRow,
  '[data-as-seq-fast]': sortFast,
  '[data-ship-map-open]': openMap,
};

function onClick(event: Event): void {
  const { target } = event;
  if (!(target instanceof Element)) return;
  const opener = target.closest<HTMLElement>('[data-as-note-open]');
  if (opener) {
    event.preventDefault();
    openNote(opener);
    return;
  }
  pressFirst(target, PRESSED);
}

function onKey(event: KeyboardEvent): void {
  if (event.key === 'Escape' && current) closeNote();
}

export function startAsNote(root: HTMLElement): void {
  listenOnDocument(root, { click: onClick, keydown: onKey }, [() => note?.modal.remove()]);
}
