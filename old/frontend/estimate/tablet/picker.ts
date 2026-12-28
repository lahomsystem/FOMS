/** 아래에서 올라오는 고르기 창. 제품 · 옵션 · 비고 · 단가 방식이 함께 쓴다. */
import { html, setHtml } from '../../shell/html';
import { button, make, textOf } from './parts';

export interface Choice {
  value: string;
  label: string;
  /** 이름 옆에 작게 붙는 글. */
  meta?: string;
}

const panel = make('div', 'wdc2-sheetpicker');
const backdrop = make('div', 'wdc2-sheetpicker-backdrop');

export function closePicker(): void {
  panel.hidden = true;
  backdrop.hidden = true;
  panel.classList.remove('wdc2-sheetpicker--product');
  document.body.classList.remove('wdc2-sheetpicker-open');
}

export function buildPicker(): void {
  setHtml(panel, html`
    <div class="wdc2-sheetpicker__grip"></div>
    <div class="wdc2-sheetpicker__hd"><span class="wdc2-sheetpicker__title"></span><button type="button" class="wdc2-sheetpicker__close" aria-label="닫기">✕</button></div>
    <div class="wdc2-sheetpicker__body" role="listbox"></div>`);
  panel.hidden = true;
  backdrop.hidden = true;
  document.body.append(backdrop, panel);
  backdrop.addEventListener('click', closePicker);
  panel.querySelector('.wdc2-sheetpicker__close')!.addEventListener('click', closePicker);
}

export function showPicker(title: string, content: readonly HTMLElement[], kind = ''): void {
  panel.querySelector('.wdc2-sheetpicker__title')!.textContent = title;
  const body = panel.querySelector('.wdc2-sheetpicker__body')!;
  body.textContent = '';
  body.append(...content);
  if (kind) panel.classList.add(`wdc2-sheetpicker--${kind}`);
  panel.hidden = false;
  backdrop.hidden = false;
  document.body.classList.add('wdc2-sheetpicker-open');
}

export function choiceButtons(choices: readonly Choice[], current: string, pick: (value: string) => void): HTMLButtonElement[] {
  return choices.map(({ value, label, meta }) => {
    const made = button('wdc2-sheetpicker__opt', label, () => {
      closePicker();
      pick(value);
    });
    made.setAttribute('role', 'option');
    if (meta) setHtml(made, html`<span class="wdc2-sheetpicker__optnm">${label}</span><span class="wdc2-sheetpicker__optmeta">${meta}</span>`);
    if (value === current) {
      made.classList.add('is-selected');
      made.setAttribute('aria-selected', 'true');
    }
    return made;
  });
}

export function choicesOf(select: HTMLSelectElement): Choice[] {
  return Array.from(select.options).filter(({ value }) => value !== '').map((option) => ({ value: option.value, label: textOf(option) }));
}
