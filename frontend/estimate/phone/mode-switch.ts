/** 옵션과 비고 줄 위에 '불러오기 | 직접' 단추를 붙인다. 누르면 줄에 있던 전환 단추를 대신 눌러 준다. */
import { html, setHtml } from '../../shell/html';
import { isShown } from '../form/swap';
import { calcText, watchRows } from './mirror';
import { labelBadge, useNumberKeys } from './small-parts';

const OPTIONS = 'additionalOptionsContainer';

function addSwitch(row: HTMLElement, toggleSelector: string, selectSelector: string): void {
  const toggle = row.querySelector<HTMLElement>(toggleSelector)!;
  const select = row.querySelector<HTMLElement>(selectSelector)!;
  row.classList.add('wd-seg-enh');
  toggle.classList.add('wd-seg-src');
  const bar = document.createElement('div');
  bar.className = 'wd-seg';
  setHtml(bar, html`
    <button type="button" class="wd-seg__btn" data-seg="select">불러오기</button>
    <button type="button" class="wd-seg__btn" data-seg="input">직접</button>`);
  row.prepend(bar);
  const current = (): string => (isShown(select) ? 'select' : 'input');
  const sync = (): void => {
    for (const button of bar.querySelectorAll<HTMLElement>('.wd-seg__btn')) button.classList.toggle('is-active', button.dataset.seg === current());
  };
  sync();
  bar.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>('.wd-seg__btn');
    if (!button) return;
    if (button.dataset.seg !== current()) toggle.click();
    sync();
  });
  select.addEventListener('change', () => setTimeout(sync, 0));
}

function addSwitches(container: Element, row: string, toggle: string, select: string): void {
  for (const one of container.querySelectorAll<HTMLElement>(`${row}:not(.wd-seg-enh)`)) addSwitch(one, toggle, select);
}

function updateOptionBadge(): void {
  const badge = labelBadge(OPTIONS);
  if (!badge) return;
  const count = document.querySelectorAll(`#${OPTIONS} .additional-option-item`).length;
  const sum = calcText('totalAdditionalPrice');
  badge.textContent = !count ? '' : sum && sum !== '0원' ? `합계 ${sum}` : `${count}개`;
}

function startOptions(container: Element): void {
  const refresh = (): void => {
    addSwitches(container, '.additional-option-item', '[data-toggle-direct-input]', '[data-category-option-select]');
    updateOptionBadge();
    useNumberKeys(container);
  };
  refresh();
  watchRows(container, refresh);
  // 금액을 다시 셈한 뒤에 합계를 읽는다.
  const later = (): void => void setTimeout(updateOptionBadge, 0);
  container.addEventListener('input', later);
  container.addEventListener('change', later);
}

function startNoteRows(container: Element): void {
  const refresh = (): void => addSwitches(container, '.note-item', '.toggle-note-type', '.note-select');
  refresh();
  watchRows(container, refresh);
}

export function startModeSwitches(): void {
  const options = document.getElementById(OPTIONS);
  const notes = document.getElementById('notesContainer');
  if (options) startOptions(options);
  if (notes) startNoteRows(notes);
}
