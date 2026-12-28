/** 비고 한 줄. 저장된 비고에서 고르거나 직접 적는다. */
import { html, type Html, NOTHING, setHtml } from '../../shell/html';
import { type ChoiceCategory, noteCategories } from '../state';
import { showSelect } from './swap';

export interface Note {
  type: 'select' | 'input';
  value: string;
}

/** 줄에서 일어난 일을 목록에 알린다. */
export interface NoteEvents {
  toggle(): void;
  remove(): void;
}

function noteValue(category: ChoiceCategory, option: { name?: string | null }): string {
  return `${category.name} > ${option.name}`;
}

function choicesOf(category: ChoiceCategory): string[] {
  if (!Array.isArray(category?.options)) return [];
  return category.options.filter((option) => option?.name).map((option) => option.name!);
}

function categoryGroup(category: ChoiceCategory): Html {
  const choices = choicesOf(category);
  if (!choices.length) return NOTHING;
  return html`<optgroup label="${category.name}">${choices.map(
    (name) => html`<option value="${noteValue(category, { name })}">${name}</option>`,
  )}</optgroup>`;
}

export function isStoredNote(value: string): boolean {
  return noteCategories().some((category) => choicesOf(category).some((name) => noteValue(category, { name }) === value));
}

/** 네 자리가 넘는 숫자에 쉼표를 넣는다. */
export function formatNumbersInText(text: string): string {
  return text.replace(/\d{4,}/g, (digits) => Number(digits).toLocaleString('ko-KR'));
}

function rowContent(index: number, choosing: boolean, alone: boolean): Html {
  return html`
    <div class="d-flex gap-2 align-items-start">
      <button type="button" class="btn btn-sm btn-outline-secondary toggle-note-type" data-note-index="${index}" title="${choosing ? '직접입력' : '옵션 선택'}">
        <i class="fas ${choosing ? 'fa-keyboard' : 'fa-list'}"></i>
      </button>
      <select class="form-select flex-grow-1 note-select" data-note-index="${index}">
        <option value="">저장된 비고 선택</option>${noteCategories().map(categoryGroup)}
      </select>
      <textarea class="form-control note-input" rows="2" placeholder="비고를 직접 입력하세요" data-note-index="${index}"></textarea>
      <button type="button" class="btn btn-sm btn-outline-danger remove-note" data-note-index="${index}" title="삭제" ${alone ? 'disabled' : ''}>
        <i class="fas fa-times"></i>
      </button>
    </div>`;
}

function listenToRow(row: HTMLElement, note: Note, events: NoteEvents): void {
  const press = (selector: string, act: () => void) =>
    row.querySelector(selector)!.addEventListener('click', (event) => {
      event.preventDefault();
      event.stopPropagation();
      act();
    });
  press('.toggle-note-type', events.toggle);
  press('.remove-note', events.remove);
  const select = row.querySelector<HTMLSelectElement>('.note-select')!;
  select.addEventListener('change', () => Object.assign(note, { type: 'select', value: select.value }));
  const written = row.querySelector<HTMLTextAreaElement>('.note-input')!;
  written.addEventListener('input', () => Object.assign(note, { type: 'input', value: written.value }));
  written.addEventListener('blur', () => {
    const formatted = formatNumbersInText(written.value);
    if (formatted === written.value) return;
    written.value = formatted;
    note.value = formatted;
  });
}

/** 고르는 줄인데 저장된 비고에 없는 글이면 직접 적은 줄로 바꿔 글을 잃지 않는다. */
export function drawNoteRow(note: Note, index: number, alone: boolean, events: NoteEvents): HTMLElement {
  if (note.type === 'select' && note.value && !isStoredNote(note.value)) note.type = 'input';
  const choosing = note.type === 'select';
  const row = document.createElement('div');
  row.className = 'note-item mb-2';
  row.id = `note-item-${index}`;
  row.dataset.noteIndex = String(index);
  setHtml(row, rowContent(index, choosing, alone));
  const select = row.querySelector<HTMLSelectElement>('.note-select')!;
  const written = row.querySelector<HTMLTextAreaElement>('.note-input')!;
  showSelect(select, written, choosing);
  (choosing ? select : written).value = note.value;
  listenToRow(row, note, events);
  return row;
}
