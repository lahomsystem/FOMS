/** 시공시간 · 도면담당자 · 시공자 칸을 표에서 바로 고친다. */
import type { Presses } from '../lib/listen';
import { refreshWorkerSuggestions } from './choices';
import { makeSaver } from './save-cell';
import { isMenuOpenFor, openSavedMenu } from './saved-menu';
import { isSavedKind, remember } from './saved-values';
import { sortRowsSoon } from './sort-rows';
import { emptyRow, INPUT, isSingle, LIST, LOAD, REMOVE, ROW, showTyped } from './text-row';

/** 처음 실린 묶음이 계속 일하므로(`main.ts`) 화면을 옮겨 다녀도 줄이 하나다. 떠나기 직전에 고친 값이 다음 화면의 저장과 뒤바뀌지 않는다. */
const saveCell = makeSaver();

interface Place {
  list: HTMLElement;
  row: HTMLElement;
  input: HTMLInputElement;
}

function placeOf(inside: Element): Place | null {
  const list = inside.closest<HTMLElement>(LIST);
  const row = inside.closest<HTMLElement>(ROW);
  const input = row?.querySelector<HTMLInputElement>(INPUT);
  return list && row && input ? { list, row, input } : null;
}

function saveList(list: HTMLElement): void {
  const { orderId, field } = list.dataset;
  if (!orderId || !field) return;
  const values = [...list.querySelectorAll<HTMLInputElement>(`input[data-field="${field}"]`)]
    .map(({ value }) => value.trim()).filter(Boolean);
  saveCell(orderId, field, isSingle(list) ? values[0] ?? '' : values);
  if (field !== 'construction_workers') return;
  refreshWorkerSuggestions();
  sortRowsSoon();
}

function saveTyped({ list, row, input }: Place): void {
  const value = showTyped(list, row, input);
  const { storageKey = '' } = list.dataset;
  if (isSavedKind(storageKey)) remember(storageKey, value);
  saveList(list);
}

/** 누를 때 이미 열었으면 다시 열지 않는다. */
function openSaved(button: Element): void {
  const place = placeOf(button);
  const kind = place?.list.dataset.listKey ?? '';
  if (!place || !isSavedKind(kind) || isMenuOpenFor(button)) return;
  openSavedMenu(button, kind, (value) => {
    place.input.value = value;
    saveTyped(place);
    place.input.focus();
  });
}

function edit(view: Element): void {
  const place = placeOf(view);
  if (!place) return;
  place.row.classList.remove('has-value', 'is-empty');
  place.row.classList.add('editing');
  place.input.focus();
}

function addRow(button: Element): void {
  const list = button.closest<HTMLElement>(LIST);
  if (!list) return;
  const row = emptyRow(list);
  list.insertBefore(row, button.closest('.actions-on-hover'));
  row.querySelector<HTMLInputElement>(INPUT)?.focus();
}

function removeRow(button: Element): void {
  const place = placeOf(button);
  if (!place) return;
  if (isSingle(place.list)) {
    place.input.value = '';
    showTyped(place.list, place.row, place.input);
  } else {
    place.row.remove();
  }
  saveList(place.list);
}

/** 보기만 하는 줄에는 글만 있다. 그 줄은 눌러도 아무 일이 없어야 하니 입력 칸이 함께 있는 글만 고른다. */
export const textPresses: Presses = {
  [`${ROW} .shipment-text-view:not(:only-child)`]: edit,
  '.btn-add-shipment-text-row': addRow,
  [REMOVE]: removeRow,
  [LOAD]: openSaved,
};

/**
 * 단추를 누르기 시작할 때 듣는다. 이 누름으로 입력 칸을 떠나면 저장하지 않도록 적어 둔다. 저장은 단추가 한다.
 * 다른 줄에 있었으면 적지 않는다. 적어 두면 다음에 정말로 고친 값이 한 번 저장되지 않는다.
 * 저장된 값 목록은 여기서 바로 연다. 입력 칸을 떠나며 줄이 옮겨지면 브라우저가 click 을 버린다.
 */
export function pressStarted(event: MouseEvent): void {
  const button = (event.target as Element).closest(`${REMOVE}, ${LOAD}`);
  const row = button?.closest<HTMLElement>(ROW);
  if (row?.contains(document.activeElement)) row.dataset.skipBlurSave = '1';
  if (!button?.matches(LOAD)) return;
  event.preventDefault();
  openSaved(button);
}

/** 입력 칸을 떠나면 저장한다. */
export function inputLeft({ target }: FocusEvent): void {
  if (!(target instanceof Element && target.matches(INPUT))) return;
  const place = placeOf(target);
  if (!place) return;
  if (place.row.dataset.skipBlurSave === '1') place.row.dataset.skipBlurSave = '';
  else saveTyped(place);
}
