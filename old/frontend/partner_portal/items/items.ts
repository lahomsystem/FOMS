/**
 * 제품 항목 카드. 항목과 규격 줄을 더하고 빼고, 저장할 때 적힌 값과 고른 사진을 모은다.
 * 새 주문은 빈 카드로 시작하고, 접수 확인 중인 주문은 서버가 그린 카드를 그대로 고친다.
 * 항목이 늘거나 줄면 카드를 담은 자리에 'pp:items-changed' 를 보낸다. 왼쪽 목록과 옵션 칸이 이것을 듣고 다시 그린다.
 */
import type { ItemJob } from '../upload/send';
import { filesOf } from '../upload/photos';
import { readOptions } from './options';

const MAX_ITEMS = 30;
const MAX_SPEC_ROWS = 20;
const SPEC_KEYS = ['spec_width', 'spec_depth', 'spec_height'];

/** 'pp:items-changed' 에 실리는 것. 뺐거나 처음 그렸을 때는 added 가 비어 있다. */
export interface ItemsChanged { added: HTMLElement | null }

/** 서버로 보내는 항목 하나. 칸 이름은 템플릿의 data-k 에서 온다. */
export interface ItemData {
  spec_rows: Record<string, string>[];
  uid?: string;
  product_name?: string;
  [key: string]: unknown;
}

export interface Collected {
  items: ItemData[];
  photoJobs: ItemJob[];
  /** 제품명이 없어 어느 항목에도 올릴 수 없는 사진의 수. */
  orphanPhotos: number;
}

function cloneTemplate(id: string): HTMLElement | null {
  const template = document.getElementById(id) as HTMLTemplateElement | null;
  return template && template.content.firstElementChild!.cloneNode(true) as HTMLElement;
}

function renumber(rows: NodeListOf<Element>, labelSelector: string, prefix: string): void {
  rows.forEach((row, i) => {
    const label = row.querySelector(labelSelector);
    if (label) label.textContent = `${prefix} ${i + 1}`;
  });
}

function setHidden(root: Element, selector: string, hidden: boolean): void {
  root.querySelectorAll<HTMLElement>(selector).forEach((button) => { button.hidden = hidden; });
}

function refreshSpecs(item: Element): void {
  const rows = item.querySelectorAll('.pp-spec');
  renumber(rows, '[data-pp-spec-no]', '규격');
  setHidden(item, '[data-pp-remove-spec]', rows.length <= 1);
  const add = item.querySelector<HTMLButtonElement>('[data-pp-add-spec]');
  if (add) add.disabled = rows.length >= MAX_SPEC_ROWS;
}

function refreshItems(container: Element, added: HTMLElement | null = null): void {
  const cards = container.querySelectorAll('.pp-item');
  renumber(cards, '[data-pp-item-no]', '항목');
  setHidden(container, '[data-pp-remove-item]', cards.length <= 1);
  container.dispatchEvent(new CustomEvent<ItemsChanged>('pp:items-changed', { detail: { added } }));
}

/** 가로 칸에 'W*D*H' 를 붙여넣으면 같은 줄의 깊이 · 높이까지 채운다. */
function onWidthPaste(event: ClipboardEvent): void {
  const input = event.target as Element;
  if (!input.matches('[data-s="spec_width"]')) return;
  const raw = event.clipboardData?.getData('text/plain').trim() ?? '';
  const parts = raw.split(/[*×]/).map((part) => part.trim());
  if (parts.length < 2 || !parts[0]) return;
  event.preventDefault();
  const row = input.closest('.pp-spec');
  SPEC_KEYS.forEach((key, i) => {
    const field = row?.querySelector<HTMLInputElement>(`[data-s="${key}"]`);
    if (field && parts[i]) field.value = parts[i];
  });
}

function addSpecRow(item: Element): void {
  const box = item.querySelector('[data-pp-specs]');
  if (!box || box.querySelectorAll('.pp-spec').length >= MAX_SPEC_ROWS) return;
  const row = cloneTemplate('ppSpecRow');
  if (!row) return;
  box.appendChild(row);
  refreshSpecs(item);
}

function addItem(container: Element): void {
  if (container.querySelectorAll('.pp-item').length >= MAX_ITEMS) return;
  const item = cloneTemplate('ppItemRow');
  if (!item) return;
  container.appendChild(item);
  addSpecRow(item);
  refreshItems(container, item);
}

function onClick(container: Element, target: Element): void {
  const item = target.closest('.pp-item');
  if (!item) return;
  if (target.closest('[data-pp-add-spec]')) {
    addSpecRow(item);
  } else if (target.closest('[data-pp-remove-spec]')) {
    if (item.querySelectorAll('.pp-spec').length > 1) target.closest('.pp-spec')?.remove();
    refreshSpecs(item);
  } else if (target.closest('[data-pp-remove-item]')) {
    if (container.querySelectorAll('.pp-item').length > 1) item.remove();
    refreshItems(container);
  }
}

/** 칸 이름이 적힌 속성으로 값을 모은다. */
function readFields(root: Element, attribute: string): Record<string, string> {
  const fields = Array.from(root.querySelectorAll<HTMLInputElement>(`[${attribute}]`));
  return Object.fromEntries(fields.map((input) => [input.getAttribute(attribute), input.value.trim()]));
}

function readSpecRows(item: Element): Record<string, string>[] {
  return Array.from(item.querySelectorAll('.pp-spec'), (row) => readFields(row, 'data-s'));
}

function readItem(item: Element): ItemData {
  const uid = item.getAttribute('data-pp-uid');
  // 단가표가 있는 협력사만 옵션을 골라 적는다. 없으면 옵션도 글로 적는 칸이라 다른 칸과 함께 읽힌다.
  const options = readOptions(item);
  return { spec_rows: readSpecRows(item), ...(uid && { uid }), ...readFields(item, 'data-k'), ...(options && { options }) };
}

/**
 * 제품명이 있는 항목만 모은다. 서버도 이름 없는 항목을 버리므로, 사진에 붙이는 index 가 서버에 저장된 항목의 차례와 같다.
 */
export function collectItems(container: Element): Collected {
  const collected: Collected = { items: [], photoJobs: [], orphanPhotos: 0 };
  container.querySelectorAll('.pp-item').forEach((item) => {
    const data = readItem(item);
    const files = filesOf(item.querySelector('[data-pp-photo-zone="item"]'));
    if (!data.product_name) {
      collected.orphanPhotos += files.length;
      return;
    }
    if (files.length) collected.photoJobs.push({ index: collected.items.length, files });
    collected.items.push(data);
  });
  return collected;
}

/** 더하기 단추는 PC 의 왼쪽 목록과 휴대폰의 카드 아래에 하나씩 있다. */
export function initItems(container: HTMLElement | null, addButtons: Iterable<Element>): void {
  if (!container) return;
  const cards = container.querySelectorAll('.pp-item');
  if (cards.length) {
    cards.forEach(refreshSpecs);
    refreshItems(container);
  } else {
    addItem(container);
  }
  container.addEventListener('click', (event) => onClick(container, event.target as Element));
  container.addEventListener('paste', onWidthPaste);
  for (const button of addButtons) button.addEventListener('click', () => addItem(container));
}
