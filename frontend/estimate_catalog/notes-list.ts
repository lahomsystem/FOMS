/** 비고 목록을 서버에서 다시 받아 그린다. */
import { html, setHtml, type Html } from '../shell/html';
import { NOTES_URL } from './notes-form';
import { noteCategories, setNoteCategories, type CatalogCategory, type CatalogOption } from './page-data';
import { errorText, type Answer } from './send';
import { showToast } from './toast';

const EMPTY = html`
  <div class="text-center py-4" id="noNotesCategories">
    <i class="fas fa-sticky-note text-muted fa-3x mb-3"></i>
    <h5 class="text-muted">등록된 비고 카테고리가 없습니다.</h5>
    <p class="text-muted">위 폼을 사용하여 비고 카테고리를 추가해주세요.</p>
  </div>`;

const TABLE = html`
  <div class="table-responsive">
    <table class="table table-bordered table-hover wdcalc-mobile-card-table" id="notesCategoriesTable">
      <thead class="table-light">
        <tr>
          <th class="wdps-col-id">ID</th>
          <th>카테고리명</th>
          <th>옵션명</th>
          <th class="wdps-col-work">작업</th>
        </tr>
      </thead>
      <tbody id="notesCategoriesTableBody"></tbody>
    </table>
  </div>`;

interface Row {
  category: CatalogCategory;
  note: CatalogOption;
  /** 분류 안에서의 자리. 번호 없는 옛 비고는 이것으로 찾는다. */
  index: number;
}

function drawRow({ category, note, index }: Row, at: number): Html {
  const categoryId = String(category.id);
  const id = note.id || '';
  return html`
    <tr data-category-id="${categoryId}" data-option-id="${id}" data-option-name="${note.name}" data-option-index="${index}">
      <td data-label="ID">${at + 1}</td>
      <td data-label="카테고리명"><strong>${category.name}</strong></td>
      <td data-label="옵션명">${note.name}</td>
      <td data-label="작업">
        <div class="d-flex gap-1">
          <button class="btn btn-sm btn-outline-primary edit-notes-option-btn" data-category-id="${categoryId}" data-option-id="${id}" data-option-name="${note.name}" data-option-index="${index}" data-category-name="${category.name}" title="수정">
            <i class="fas fa-edit"></i> 수정
          </button>
          <button class="btn btn-sm btn-outline-danger delete-notes-option-btn" data-category-id="${categoryId}" data-option-id="${id}" data-option-name="${note.name}" data-option-index="${index}" title="삭제">
            <i class="fas fa-trash"></i> 삭제
          </button>
        </div>
      </td>
    </tr>`;
}

function listRows(): Row[] {
  return noteCategories().flatMap((category) => (Array.isArray(category?.options)
    ? category.options.map((note, index) => ({ category, note, index }))
    : []));
}

function draw(): void {
  const container = document.getElementById('notesCategoriesListContainer')!;
  const rows = listRows();
  // 번호 있는 비고가 하나도 없으면 비었다고 본다.
  if (!rows.some(({ note }) => note?.id)) {
    setHtml(container, EMPTY);
    return;
  }
  if (!document.getElementById('notesCategoriesTableBody')) setHtml(container, TABLE);
  const named = rows.filter(({ note }) => note?.name);
  setHtml(document.getElementById('notesCategoriesTableBody')!, html`${named.map(drawRow)}`);
}

export async function refreshNotes(): Promise<void> {
  try {
    const response = await fetch(NOTES_URL);
    if (!response.ok) throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    const answer: Answer = await response.json();
    if (!answer.success) throw new Error(answer.message || '알 수 없는 오류');
    setNoteCategories(answer.categories || []);
    draw();
  } catch (error) {
    console.error('비고 목록을 받지 못했습니다', error);
    showToast(`목록을 불러오는 중 오류가 발생했습니다: ${errorText(error)}`, false);
  }
}
