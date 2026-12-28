/** 아래에서 올라오는 입력 창. 큰 화면의 입력 칸을 옮겨 담으므로 저장은 그쪽 코드가 그대로 한다. */
import { html, setHtml } from '../../shell/html';
import type { Tab } from './tabs';

const FORMS: Record<Tab, { form: string; name: string; add: string; reset: string }> = {
  product: { form: 'productForm', name: '제품', add: '제품 추가', reset: 'resetFormBtn' },
  option: { form: 'additionalOptionForm', name: '추가 옵션', add: '추가 옵션 추가', reset: 'resetAdditionalOptionFormBtn' },
  note: { form: 'notesCategoryForm', name: '비고', add: '비고 추가', reset: 'resetNotesCategoryFormBtn' },
};
const FOCUS_AFTER = 60;

function sheetOf(key: Tab): HTMLElement | null {
  return document.querySelector(`.wdps-sheet[data-ps-sheet="${key}"]`);
}

function backdropOf(key: Tab): HTMLElement | null {
  return document.querySelector(`[data-ps-backdrop="${key}"]`);
}

function closeSheet(key: Tab): void {
  for (const part of [sheetOf(key), backdropOf(key)]) if (part) part.hidden = true;
  document.body.classList.remove('wdps-sheet-open');
}

export function openSheet(key: Tab, title: string): void {
  const sheet = sheetOf(key);
  const backdrop = backdropOf(key);
  if (!sheet || !backdrop) return;
  sheet.querySelector('.wdps-sheet__title')!.textContent = title;
  sheet.hidden = false;
  backdrop.hidden = false;
  document.body.classList.add('wdps-sheet-open');
  const first = sheet.querySelector<HTMLElement>('input:not([type=hidden]), select, textarea');
  setTimeout(() => first?.focus(), FOCUS_AFTER);
}

/** 고치던 것을 비우고 연다. */
export function openEmptySheet(key: Tab): void {
  document.getElementById(FORMS[key].reset)?.click();
  openSheet(key, FORMS[key].add);
}

function moveForm(key: Tab): void {
  const { form, name } = FORMS[key];
  const backdrop = document.createElement('div');
  backdrop.className = 'wdps-backdrop';
  backdrop.dataset.psBackdrop = key;
  const sheet = document.createElement('div');
  sheet.className = 'wdps-sheet';
  sheet.dataset.psSheet = key;
  backdrop.hidden = sheet.hidden = true;
  setHtml(sheet, html`
    <div class="wdps-sheet__grip"></div>
    <div class="wdps-sheet__head"><span class="wdps-sheet__title">${name} 추가</span><button type="button" class="wdps-icon" data-ps-sheet-close aria-label="닫기">✕</button></div>
    <div class="wdps-sheet__body"></div>`);
  document.body.append(backdrop, sheet);
  sheet.querySelector('.wdps-sheet__body')!.append(document.getElementById(form)!);
  backdrop.addEventListener('click', () => closeSheet(key));
  sheet.querySelector('[data-ps-sheet-close]')!.addEventListener('click', () => closeSheet(key));
}

export function buildSheets(): void {
  moveForm('product');
  moveForm('option');
  moveForm('note');
}
