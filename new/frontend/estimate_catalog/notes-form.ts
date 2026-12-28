/** 비고 입력 칸. 저장하면 새 분류를 만들거나, 있던 분류에 넣거나, 고르던 비고를 고친다. */
import { field, scrollToForm } from './fields';
import { findById, noteCategories, setNoteCategories, type CatalogOption } from './page-data';
import { errorText, postJson, readOkAnswer, reloadSoon, renameCategory, SERVER_ERROR, type Answer, type Editing } from './send';
import { showToast } from './toast';

export const NOTES_URL = '/api/wdcalculator/notes/categories';

let editing: Editing = { categoryId: null, optionId: null };

/** 서버의 목록이 바뀐 것을 확인하고 새로 고친다. 목록을 받다 끊겨도 저장은 끝났으니 새로 고친다. */
async function reloadWithSaved(): Promise<void> {
  try {
    const answer: Answer = await (await fetch(NOTES_URL)).json();
    if (!answer.success) {
      showToast('목록을 불러오는 중 오류가 발생했습니다.', false);
      return;
    }
    setNoteCategories(answer.categories || []);
  } catch (error) {
    console.error('저장한 뒤 비고 목록을 받지 못했습니다', error);
  }
  reloadSoon();
}

async function save(url: string, body: object, read: (response: Response) => Promise<Answer>): Promise<void> {
  try {
    const answer = await read(await postJson(url, body));
    // 오류 글이 화면에 그대로 뜨므로 빈 답일 때도 옛 화면처럼 성공 여부부터 읽는다.
    const saved = Boolean(answer.success);
    showToast(answer.message, saved);
    if (saved) void reloadWithSaved();
  } catch (error) {
    console.error('비고를 저장하지 못했습니다', error);
    showToast(`${SERVER_ERROR}: ${errorText(error)}`, false);
  }
}

function saveNote(categoryId: unknown, note: object): Promise<void> {
  return save(`${NOTES_URL}/${categoryId}/options`, note, readOkAnswer);
}

async function changeNote(categoryId: number, categoryName: string, note: object): Promise<void> {
  const category = findById(noteCategories(), categoryId);
  if (!category) {
    showToast('카테고리를 찾을 수 없습니다.', false);
    return;
  }
  if (category.name !== categoryName) {
    const answer = await renameCategory(NOTES_URL, categoryId, categoryName);
    if (!answer) return;
    // 기다리는 사이 목록을 다시 받았을 수 있어 새로 찾는다.
    const { category: renamed } = answer;
    const current = findById(noteCategories(), categoryId);
    if (renamed) setNoteCategories(noteCategories().map((one) => (one === current ? renamed : one)));
  }
  await saveNote(categoryId, note);
}

function addNote(categoryName: string, note: object): Promise<void> {
  const categoryId = noteCategories().find((one) => one && one.name === categoryName)?.id;
  if (categoryId) return saveNote(categoryId, note);
  // 새 분류만은 실패한 상태여도 서버가 적어 준 글을 앞말 없이 그대로 띄운다.
  return save(NOTES_URL, { name: categoryName, options: [note] }, (response) => response.json());
}

function submit(event: Event): void {
  event.preventDefault();
  const categoryName = field('notesCategoryName').value.trim();
  const name = field('notesOptionName').value.trim();
  if (!categoryName || !name) {
    showToast('모든 필드를 올바르게 입력해주세요.', false);
    return;
  }
  void (editing.categoryId && editing.optionId
    ? changeNote(editing.categoryId, categoryName, { id: editing.optionId, name })
    : addNote(categoryName, { id: null, name }));
}

function clear(): void {
  (document.getElementById('notesCategoryForm') as HTMLFormElement).reset();
  field('notesCategoryId').value = '';
  field('notesCategoryCategoryId').value = '';
  editing = { categoryId: null, optionId: null };
}

export function fillNoteForm(categoryId: number, categoryName: string, note: CatalogOption): void {
  editing = { categoryId, optionId: note.id };
  field('notesCategoryName').value = categoryName;
  field('notesOptionName').value = note.name;
  field('notesCategoryId').value = String(note.id || '');
  field('notesCategoryCategoryId').value = String(categoryId);
  scrollToForm('notesCategoryForm', { block: 'start' });
}

export function startNoteForm(): void {
  field('notesCategoryForm').addEventListener('submit', submit);
  field('resetNotesCategoryFormBtn').addEventListener('click', clear);
}
