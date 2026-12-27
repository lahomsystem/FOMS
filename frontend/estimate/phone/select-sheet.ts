/** 휴대폰에서 고르기 칸을 누르면 기기의 고르기 창 대신 화면 아래에서 올라오는 창을 띄운다. */
import { html, setHtml } from '../../shell/html';

const FIELDS = 'select.base-product-select, select[data-category-option-select], select.note-select';
const LABEL_AREA = '.field, .mb-3, .col-md-5, .base-select-area, .base-component-row';

function hide(): void {
  for (const part of document.querySelectorAll<HTMLElement>('.wd-selsheet, .wd-selsheet-backdrop')) part.hidden = true;
}

function buildSheet(): HTMLElement {
  const backdrop = document.createElement('div');
  backdrop.className = 'wd-selsheet-backdrop';
  const sheet = document.createElement('div');
  sheet.className = 'wd-selsheet';
  setHtml(sheet, html`
    <div class="wd-msheet__grip"></div>
    <div class="wd-msheet__head"><span class="wd-selsheet__title">선택</span><button type="button" class="wd-mhead__btn" data-wd-selclose aria-label="닫기">✕</button></div>
    <div class="wd-selsheet__body"></div>`);
  document.body.append(backdrop, sheet);
  backdrop.addEventListener('click', hide);
  sheet.querySelector('[data-wd-selclose]')!.addEventListener('click', hide);
  return sheet;
}

function choiceButton(select: HTMLSelectElement, option: HTMLOptionElement): HTMLElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = `wd-selsheet__opt${option.value === select.value ? ' is-active' : ''}`;
  button.textContent = option.textContent;
  button.addEventListener('click', () => {
    if (select.value !== option.value) {
      select.value = option.value;
      select.dispatchEvent(new Event('change', { bubbles: true }));
    }
    hide();
  });
  return button;
}

function open(select: HTMLSelectElement): void {
  const sheet = document.querySelector<HTMLElement>('.wd-selsheet') ?? buildSheet();
  const label = select.closest(LABEL_AREA)?.querySelector('label')?.textContent?.trim();
  sheet.querySelector('.wd-selsheet__title')!.textContent = label || '선택';
  const body = sheet.querySelector('.wd-selsheet__body')!;
  body.textContent = '';
  body.append(...Array.from(select.options, (option) => choiceButton(select, option)));
  for (const part of document.querySelectorAll<HTMLElement>('.wd-selsheet, .wd-selsheet-backdrop')) part.hidden = false;
  body.querySelector('.is-active')?.scrollIntoView({ block: 'center' });
}

function openFor(event: Event): void {
  const select = (event.target as Element).closest<HTMLSelectElement>(FIELDS);
  if (!select) return;
  event.preventDefault();
  open(select);
}

/** 줄이 나중에 생기므로 화면 전체에서 듣는다. 계산기는 늘 문서째 새로 열려 겹쳐 쌓이지 않는다. */
export function startSelectSheet(): void {
  document.body.addEventListener('mousedown', openFor);
  document.body.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') openFor(event);
  });
}
