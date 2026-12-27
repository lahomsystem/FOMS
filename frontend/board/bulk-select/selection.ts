/**
 * 고른 주문을 세어 줄에 색을 칠하고, 화면 위에 '몇 건 선택됨' 바를 띄운다.
 * 무엇을 골랐는지는 표의 체크박스가 기억한다. 상태를 한꺼번에 바꾸는 칸과 단추도 표 위에 이미 있는 것을 쓴다.
 */
import { html, setHtml } from '../../shell/html';

const GRID = '#erp-grid';
export const CHECKBOX = '.erp-grid-order-check';
const SELECT_ALL_ID = 'erp-grid-select-all';

let selecting = false;
let bar: HTMLElement | null = null;

export function isSelecting(): boolean {
  return selecting;
}

export function findGrid(): HTMLElement | null {
  return document.querySelector<HTMLElement>(GRID);
}

function findCheckboxes(): HTMLInputElement[] {
  return Array.from(document.querySelectorAll<HTMLInputElement>(`${GRID} ${CHECKBOX}`));
}

/** 표 위의 상태 바꾸기 칸과 이 바가 함께 알도록 체크박스가 바뀌었다고 알린다. */
export function setChecked(checkbox: HTMLInputElement, checked: boolean): void {
  checkbox.checked = checked;
  checkbox.dispatchEvent(new Event('change', { bubbles: true }));
}

function goToStageSelect(): void {
  const select = document.getElementById('erp-grid-bulk-status');
  select?.scrollIntoView({ block: 'nearest' });
  select?.focus();
}

function clearSelection(): void {
  for (const checkbox of findCheckboxes()) {
    if (checkbox.checked) setChecked(checkbox, false);
  }
  const selectAll = document.getElementById(SELECT_ALL_ID) as HTMLInputElement | null;
  if (selectAll) selectAll.checked = false;
  stopSelecting();
}

function makeBar(): HTMLElement {
  const made = document.createElement('div');
  made.className = 'foms-tablet-bulk-bar';
  made.setAttribute('role', 'toolbar');
  made.setAttribute('aria-label', '선택 작업');
  setHtml(made, html`
    <span class="foms-tablet-bulk-bar__count"><strong>0</strong>건 선택됨</span>
    <button type="button" class="foms-tablet-bulk-bar__action">상태 일괄 변경</button>
    <button type="button" class="foms-tablet-bulk-bar__clear">선택 해제</button>`);
  made.querySelector('.foms-tablet-bulk-bar__action')?.addEventListener('click', goToStageSelect);
  made.querySelector('.foms-tablet-bulk-bar__clear')?.addEventListener('click', clearSelection);
  document.body.append(made);
  return made;
}

function startSelecting(count: number): void {
  selecting = true;
  document.body.classList.add('foms-tablet-bulk-mode');
  bar ??= makeBar();
  const number = bar.querySelector('strong');
  if (number) number.textContent = String(count);
  bar.hidden = false;
}

export function stopSelecting(): void {
  selecting = false;
  document.body.classList.remove('foms-tablet-bulk-mode');
  if (bar) bar.hidden = true;
}

export function syncSelection(): void {
  const checkboxes = findCheckboxes();
  for (const checkbox of checkboxes) {
    checkbox.closest('tr.erp-main-row')?.classList.toggle('foms-tablet-bulk-selected', checkbox.checked);
  }
  const count = checkboxes.filter((checkbox) => checkbox.checked).length;
  if (count > 0) startSelecting(count);
  else stopSelecting();
}

export function onCheckChange({ target }: Event): void {
  if (!(target instanceof Element)) return;
  if (target.matches(CHECKBOX) || target.id === SELECT_ALL_ID) syncSelection();
}

/** 바는 화면 밖에 붙어 있어 화면이 바뀌어도 남는다. 떠날 때 직접 치운다. */
export function removeBar(): void {
  bar?.remove();
  bar = null;
}
