/** 입력 칸의 비고 목록. 줄은 늘 하나 이상 있다. */
import { openNotePicker } from '../picker/multi-add';
import { noteCategories } from '../state';
import { drawNoteRow, isStoredNote, type Note } from './note-row';

let notes: Note[] = [];

function emptyNote(): Note {
  return { type: 'select', value: '' };
}

/** 다시 그린 줄은 맨 아래로 간다. */
function drawNote(index: number): void {
  const container = document.getElementById('notesContainer');
  const note = notes[index];
  if (!container || !note) return;
  document.getElementById(`note-item-${index}`)?.remove();
  container.appendChild(drawNoteRow(note, index, notes.length <= 1, {
    toggle: () => {
      note.type = note.type === 'select' ? 'input' : 'select';
      drawNote(index);
    },
    remove: () => removeNote(index),
  }));
}

function removeNote(index: number): void {
  if (notes.length <= 1) return;
  notes.splice(index, 1);
  drawNotes(notes);
}

function drawNotes(next: Note[]): void {
  notes = next.length ? next : [emptyNote()];
  const container = document.getElementById('notesContainer');
  if (container) container.textContent = '';
  notes.forEach((_, index) => drawNote(index));
}

export function addNoteItem(type: Note['type']): void {
  notes.push({ type, value: '' });
  drawNote(notes.length - 1);
}

/** 고르기 창에서 고른 비고를 뒤에 붙인다. 빈 줄 하나만 있었으면 그 자리에 넣는다. */
export function addNotesBulk(values: readonly string[]): void {
  if (!values.length) return;
  const kept = notes.length === 1 && !notes[0]!.value.trim() ? [] : notes;
  const added = values.filter((value) => value?.trim()).map((value): Note => ({ type: 'select', value }));
  drawNotes([...kept, ...added]);
}

/** 저장할 비고 글. 줄마다 한 줄이고 빈 줄은 뺀다. */
export function collectNotes(): string {
  return notes.map(({ value }) => value).filter((value) => value.trim()).join('\n');
}

/** 저장된 비고 글을 줄로 나눠 채운다. */
export function loadNotes(text: string | null | undefined): void {
  const lines = (text ?? '').split('\n').map((line) => line.trim()).filter(Boolean);
  // 저장해 둔 비고가 하나도 없는 회사에서는 앞에 적힌 줄이 그대로 남는다.
  if (lines.length && !noteCategories().length) return;
  drawNotes(lines.map((value): Note => ({ type: isStoredNote(value) ? 'select' : 'input', value })));
}

export function resetNotes(): void {
  drawNotes([]);
}

export function formatNotesText(text: string | null | undefined): string {
  if (!text?.trim()) return '';
  return text.split('\n').map((line) => line.trim()).join('\n');
}

export function startNotes(): void {
  document.getElementById('btnAddNote')?.addEventListener('click', () => {
    if (!openNotePicker()) addNoteItem('select');
  });
  resetNotes();
}
