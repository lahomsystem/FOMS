/** 비고 목록의 수정 · 삭제 단추. 옛 비고에는 번호가 없는 것이 있어 자리와 이름으로도 찾는다. */
import { readIds } from './fields';
import { fillNoteForm, NOTES_URL, startNoteForm } from './notes-form';
import { refreshNotes } from './notes-list';
import { findById, noteCategories, type CatalogCategory, type CatalogOption } from './page-data';
import { sendDelete } from './send';
import { showToast } from './toast';

const RELOAD_ADVICE = ' 페이지를 새로고침해주세요.';

interface Clicked {
  id: number;
  /** 분류 안에서의 자리. 적혀 있지 않으면 -1. */
  index: number;
  name: string | undefined;
}

function readClicked({ dataset }: HTMLElement): Clicked {
  return {
    id: parseInt(dataset.optionId ?? '', 10),
    index: dataset.optionIndex ? parseInt(dataset.optionIndex, 10) : -1,
    name: dataset.optionName,
  };
}

function byName(notes: CatalogOption[], { name }: Clicked): CatalogOption | undefined {
  return name ? notes.find((note) => note?.name === name) : undefined;
}

/** 그 자리의 비고. 그사이 목록이 바뀌어 이름이 다르면 없는 것으로 본다. */
function byIndex(notes: CatalogOption[], { index, name }: Clicked): CatalogOption | undefined {
  const note = notes[index];
  return note && name && note.name !== name ? undefined : note;
}

function findToEdit(notes: CatalogOption[], clicked: Clicked): CatalogOption | undefined {
  return findById(notes, clicked.id) || byIndex(notes, clicked) || byName(notes, clicked);
}

/** 고칠 때와 달리 자리를 먼저 본다. 자리가 맞지 않을 때만 이름으로, 이름도 없으면 번호로 찾는다. */
function findToDelete(notes: CatalogOption[], clicked: Clicked): CatalogOption | undefined {
  const { index, name } = clicked;
  if (index >= 0 && index < notes.length) {
    return notes[index] && (byIndex(notes, clicked) || byName(notes, clicked));
  }
  return name ? byName(notes, clicked) : findById(notes, clicked.id);
}

interface Place {
  categoryId: number;
  category: CatalogCategory;
  notes: CatalogOption[];
}

/** 누른 단추의 분류. 찾지 못하면 `advice` 를 붙여 알리고 `null`. */
function findPlace(button: HTMLElement, advice = ''): Place | null {
  const ids = readIds('옵션', [button.dataset.categoryId]);
  if (!ids) return null;
  const category = findById(noteCategories(), ids[0]!);
  if (category && Array.isArray(category.options)) return { categoryId: ids[0]!, category, notes: category.options };
  showToast(`카테고리를 찾을 수 없습니다.${advice}`, false);
  return null;
}

function editNote(button: HTMLElement): void {
  const place = findPlace(button);
  if (!place) return;
  const note = findToEdit(place.notes, readClicked(button));
  if (note) fillNoteForm(place.categoryId, button.dataset.categoryName || place.category.name, note);
  else showToast('옵션을 찾을 수 없습니다.', false);
}

function deleteNote(button: HTMLElement): void {
  const place = findPlace(button, RELOAD_ADVICE);
  if (!place) return;
  const clicked = readClicked(button);
  const note = findToDelete(place.notes, clicked);
  if (!note) return showToast(`옵션을 찾을 수 없습니다.${RELOAD_ADVICE}`, false);
  const noteId = note.id ?? (clicked.index >= 0 ? clicked.index : NaN);
  if (Number.isNaN(Number(noteId))) return showToast(`옵션 정보를 불러올 수 없습니다.${RELOAD_ADVICE}`, false);
  askAndDelete(place.categoryId, noteId, note.name);
}

function askAndDelete(categoryId: number, noteId: number | string, name: string): void {
  const target = name ? `"${name}"` : '이';
  if (!confirm(`정말 ${target} 비고 옵션을 삭제하시겠습니까?\n삭제된 옵션은 복구할 수 없습니다.`)) return;
  const inCategory = `.delete-notes-option-btn[data-category-id="${categoryId}"]`;
  void sendDelete({
    url: `${NOTES_URL}/${categoryId}/options/${noteId}`,
    button: document.querySelector<HTMLButtonElement>(
      `${inCategory}[data-option-id="${noteId}"], ${inCategory}[data-option-index="${noteId}"]`,
    ),
    done: '비고 옵션이 삭제되었습니다.',
    failed: '비고 옵션 삭제에 실패했습니다.',
    after: () => void refreshNotes(),
  });
}

export function startNotes(): void {
  startNoteForm();
  // 목록은 다시 그려지므로 바깥 상자에서 한 번만 듣는다.
  document.getElementById('notesCategoriesListContainer')!.addEventListener('click', (event) => {
    const target = event.target as Element;
    const button = target.closest<HTMLElement>('.edit-notes-option-btn, .delete-notes-option-btn');
    if (!button) return;
    event.preventDefault();
    event.stopPropagation();
    if (button.classList.contains('edit-notes-option-btn')) editNote(button);
    else deleteNote(button);
  });
}
