/** 현장주소 아래에 덧붙인 글을 고치고 저장한다. 한 줄만 고쳐도 그 주문의 줄을 모두 보낸다. */
import { colorOf, EXTRA_ROW, newExtraRow, paintInput, paintView, partsOf } from './extra-row';
import type { ExtraParts } from './extra-row';
import type { SaveCell } from './save-cell';
import { makeSaver } from './save-cell';
import { openSavedMenu } from './saved-menu';
import { remember } from './saved-values';

/** 줄이 생긴 까닭. 서버가 그렸거나, [+] 로 더했거나, 저장된 주소를 불러와 더했다. */
type Origin = 'server' | 'added' | 'loaded';

function saveAll(list: HTMLElement, orderId: string, saveCell: SaveCell): void {
  const lines = [...list.querySelectorAll<HTMLElement>(EXTRA_ROW)].flatMap((row) => {
    const parts = partsOf(row);
    return parts ? [{ text: parts.input.value.trim(), color: colorOf(parts) }] : [];
  });
  saveCell(orderId, 'site_extra', lines.filter(({ text }) => text));
}

/** 고칠 수 없는 사람의 줄에는 입력 칸이 없다. */
function edit(row: HTMLElement): void {
  row.classList.remove('has-value');
  row.classList.add('editing');
  row.querySelector<HTMLInputElement>('.site-extra-input')?.focus();
}

/** 저장된 주소를 골라 이 줄에 넣는다. */
function loadInto(parts: ExtraParts, button: Element, origin: Origin, save: () => void): void {
  openSavedMenu(button, 'site_extra', (text) => {
    parts.input.value = text;
    parts.view.textContent = text;
    if (origin === 'server') paintView(parts);
    parts.row.classList.add('has-value');
    parts.row.classList.remove('editing');
    save();
    remember('site_extra', text);
  });
}

/** 불러와 더한 줄은 글을 눌러도 입력 칸이 열리지 않고, 고친 글을 기억하지 않는다. */
function wireRow(parts: ExtraParts, origin: Origin, save: () => void): void {
  const { row, view, input, color } = parts;
  const reopens = origin !== 'loaded';
  if (reopens) view.addEventListener('click', () => edit(row));
  input.addEventListener('blur', () => {
    const text = input.value.trim();
    view.textContent = text;
    paintView(parts);
    row.classList.toggle('has-value', Boolean(text));
    if (reopens) row.classList.toggle('editing', !text);
    save();
    if (reopens) remember('site_extra', text);
  });
  color.addEventListener('change', () => {
    paintInput(parts);
    if (!reopens) paintView(parts);
    save();
  });
  row.querySelector('.shipment-btn-load-saved-site-extra-row')?.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    loadInto(parts, event.currentTarget as Element, origin, save);
  });
  for (const button of row.querySelectorAll('.line-remove-btn, .btn-remove-site-extra')) {
    button.addEventListener('click', () => {
      row.remove();
      save();
    });
  }
}

/** 주문 하나의 덧붙인 글 목록. */
interface Extras {
  list: HTMLElement;
  orderId: string;
  save: () => void;
}

function extrasOf(button: HTMLElement, saveCell: SaveCell): Extras | null {
  const list = button.closest('ul');
  const { orderId = '' } = button.dataset;
  return list && { list, orderId, save: () => saveAll(list, orderId, saveCell) };
}

function insertRow({ list, orderId, save }: Extras, before: Element | null, text: string, origin: Origin): void {
  const row = newExtraRow(orderId, text);
  list.insertBefore(row, before);
  const parts = partsOf(row);
  if (parts) wireRow(parts, origin, save);
}

function wireAddButton(button: HTMLElement, saveCell: SaveCell): void {
  const extras = extrasOf(button, saveCell);
  if (extras) button.addEventListener('click', () => insertRow(extras, button.closest('li'), '', 'added'));
}

/** 저장된 주소를 고르면 줄을 더하고 바로 저장한다. */
function wireLoadButton(button: HTMLElement, saveCell: SaveCell): void {
  const extras = extrasOf(button, saveCell);
  if (!extras) return;
  button.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    openSavedMenu(button, 'site_extra', (text) => {
      insertRow(extras, extras.list.querySelector('li.address-row-actions'), text, 'loaded');
      extras.save();
    });
  });
}

/** 지금 화면에 있는 줄과 단추에 건다. */
export function wireSiteExtras(): void {
  const saveCell = makeSaver();
  for (const row of document.querySelectorAll<HTMLElement>(EXTRA_ROW)) {
    const parts = partsOf(row);
    const list = row.parentElement;
    const orderId = list?.dataset.orderId;
    if (parts && list && orderId) wireRow(parts, 'server', () => saveAll(list, orderId, saveCell));
    else row.querySelector('.site-extra-view')?.addEventListener('click', () => edit(row));
  }
  for (const button of document.querySelectorAll<HTMLElement>('.btn-add-site-extra')) wireAddButton(button, saveCell);
  for (const button of document.querySelectorAll<HTMLElement>('.shipment-btn-load-saved-site-extra')) wireLoadButton(button, saveCell);
}
