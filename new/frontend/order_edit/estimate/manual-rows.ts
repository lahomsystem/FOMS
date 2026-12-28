/** 견적서 품목 표를 그리고, 직접 넣은 줄을 더하고 지우고 고친다. */
import { erpSaveStructured } from '../shared/save';
import { scheduleEstimateColumnRefresh } from './columns';
import { type EstimateView, type SheetItem, dropImage } from './mobile-preview';
import {
  type EstimatePreview,
  type ManualField,
  type ManualRow,
  appendManualCell,
  cloneManualRows,
  fmtMoney,
  getEstimatePreviewState,
  makeCellInput,
  makeManualRowId,
  manualRowsFromResponse,
} from './words';

const SAVE_DELAY_MS = 600;

function keepManualRows(view: EstimateView): void {
  getEstimatePreviewState().manual_rows = cloneManualRows(view.manualRows);
}

/** 글자를 적는 동안에는 기다렸다가 멈추면 주문을 저장한다. */
function scheduleSave(view: EstimateView): void {
  view.dirty = true;
  dropImage(view);
  keepManualRows(view);
  window.clearTimeout(view.saveTimer);
  view.saveTimer = window.setTimeout(() => {
    erpSaveStructured({ redirect: false, _skipValidation: true }).catch((err: unknown) => {
      console.error('[estimate-preview] 수동 행 저장 실패:', err);
    });
  }, SAVE_DELAY_MS);
}

function appendManualRow(tbody: HTMLElement, row: ManualRow): void {
  const tr = document.createElement('tr');
  tr.className = 'erp-est-manual-row';
  tr.setAttribute('data-est-manual-id', row.id);

  const tdName = document.createElement('td');
  const nameWrap = document.createElement('div');
  nameWrap.className = 'erp-est-manual-name-wrap';
  nameWrap.appendChild(makeCellInput(row, 'product_name', false));

  const deleteBtn = document.createElement('button');
  deleteBtn.type = 'button';
  deleteBtn.className = 'erp-est-manual-delete erp-est-edit-control';
  deleteBtn.setAttribute('data-est-delete-manual-id', row.id);
  deleteBtn.setAttribute('title', '행 삭제');
  deleteBtn.setAttribute('aria-label', '수동 행 삭제');
  deleteBtn.innerHTML = '<i class="fas fa-trash-alt"></i>';
  nameWrap.appendChild(deleteBtn);

  tdName.appendChild(nameWrap);
  tr.appendChild(tdName);
  appendManualCell(tr, row, 'spec', 'erp-est-td-spec', true);
  appendManualCell(tr, row, 'color', '', false);
  appendManualCell(tr, row, 'quantity', '', false);
  appendManualCell(tr, row, 'amount', 'text-end', false);
  tbody.appendChild(tr);
}

function appendAddControlRow(tbody: HTMLElement, afterIndex: number): void {
  const tr = document.createElement('tr');
  tr.className = 'erp-est-add-row erp-est-edit-control';
  const td = document.createElement('td');
  td.colSpan = 5;

  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'erp-est-add-row-btn';
  btn.setAttribute('data-est-add-after-index', String(afterIndex));
  btn.setAttribute('title', '행 추가');
  btn.setAttribute('aria-label', '수동 행 추가');
  btn.innerHTML = '<i class="fas fa-plus"></i>';

  td.appendChild(btn);
  tr.appendChild(td);
  tbody.appendChild(tr);
}

function appendCell(tr: HTMLElement, text: unknown, className = ''): void {
  const td = document.createElement('td');
  td.textContent = String(text);
  if (className) td.className = className;
  tr.appendChild(td);
}

function renderReadOnlyItemRow(tbody: HTMLElement, item: SheetItem): void {
  const tr = document.createElement('tr');
  appendCell(tr, item.product_name || '-');
  appendCell(tr, item.spec || '-', 'erp-est-td-spec');
  appendCell(tr, item.color || '-');
  appendCell(tr, item.quantity || 1);
  appendCell(tr, fmtMoney(item.amount || item.unit_price || 0), 'text-end');
  tbody.appendChild(tr);
}

/** 직접 넣은 줄은 `after_index` 번째 품목 바로 아래에 둔다. -1 이면 맨 위다. */
function renderManualRowsAfter(view: EstimateView, tbody: HTMLElement, afterIndex: number): void {
  view.manualRows
    .filter((row) => Number(row.after_index) === afterIndex)
    .forEach((row) => appendManualRow(tbody, row));
}

export function renderItems(view: EstimateView, items: SheetItem[] | null | undefined, saved: EstimatePreview): void {
  const tbody = document.getElementById('est-items-tbody');
  if (!tbody) return;

  tbody.querySelectorAll('tr:not(#est-items-empty)').forEach((row) => row.remove());
  view.items = (items || []).filter((item) => !item || item.source !== 'manual');
  view.manualRows = manualRowsFromResponse(items, saved);
  keepManualRows(view);

  const isEmpty = view.items.length === 0 && view.manualRows.length === 0;
  document.getElementById('est-items-empty')?.classList.toggle('erp-est-hidden', !isEmpty);

  renderManualRowsAfter(view, tbody, -1);
  if (view.items.length === 0) appendAddControlRow(tbody, -1);
  view.items.forEach((item, index) => {
    renderReadOnlyItemRow(tbody, item);
    renderManualRowsAfter(view, tbody, index);
    appendAddControlRow(tbody, index);
  });
}

function redrawAndSave(view: EstimateView): void {
  renderItems(view, view.items, { manual_rows: view.manualRows });
  scheduleSave(view);
  scheduleEstimateColumnRefresh();
}

function addManualRow(view: EstimateView, afterIndex: number): void {
  view.manualRows.push({
    id: makeManualRowId(),
    after_index: Number.isInteger(afterIndex) ? afterIndex : -1,
    product_name: '',
    spec: '',
    color: '',
    quantity: '',
    amount: '',
    affects_total: false,
  });
  redrawAndSave(view);
}

function deleteManualRow(view: EstimateView, rowId: string | null): void {
  view.manualRows = view.manualRows.filter((row) => row.id !== rowId);
  redrawAndSave(view);
}

function updateManualRow(view: EstimateView, input: HTMLInputElement | HTMLTextAreaElement): void {
  const rowId = input.getAttribute('data-est-manual-id');
  const field = input.getAttribute('data-est-manual-field') as ManualField;
  view.manualRows.filter((row) => row.id === rowId).forEach((row) => { row[field] = input.value; });
  scheduleSave(view);
}

export function bindManualRows(view: EstimateView): void {
  const tbody = document.getElementById('est-items-tbody');
  if (!tbody) return;

  tbody.addEventListener('click', (e) => {
    const target = e.target as Element;
    const addBtn = target.closest('[data-est-add-after-index]');
    if (addBtn) {
      addManualRow(view, Number(addBtn.getAttribute('data-est-add-after-index')));
      return;
    }
    const deleteBtn = target.closest('[data-est-delete-manual-id]');
    if (deleteBtn) deleteManualRow(view, deleteBtn.getAttribute('data-est-delete-manual-id'));
  });

  tbody.addEventListener('input', (e) => {
    const target = e.target as HTMLInputElement | HTMLTextAreaElement;
    if (target.matches('[data-est-manual-field][data-est-manual-id]')) updateManualRow(view, target);
  });
}
