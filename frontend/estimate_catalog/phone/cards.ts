/** 휴대폰에서 표 대신 보이는 카드. 연필과 휴지통은 큰 화면 표의 단추를 대신 누른다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { openSheet } from './sheet';
import { showCount, type Tab } from './tabs';

type Id = string | number;
interface Product {
  id: Id; name?: string; category?: string; pricing_type?: string; price_1m?: number; price_30cm?: number; price_1cm?: number;
  coupon_type?: string; coupon_value?: number | string;
}
interface Item { id?: Id; name?: string; price?: number }
interface Group { id: Id; name?: string; options?: (Item | null)[] }
/** 표에서 짝이 되는 단추를 찾는 말. */
interface Row { group: Group; item: Item; place: number }

/** 서버가 화면에 처음 실은 값. 읽지 못했다는 알림은 큰 화면 쪽이 띄운다. */
function firstData<T>(id: string): T[] {
  try {
    return (JSON.parse(document.getElementById(id)?.textContent ?? '[]') as T[] | null) || [];
  } catch (error) {
    console.error('제품 설정 값을 읽지 못했습니다.', error);
    return [];
  }
}

function won(value: unknown): string {
  return (Number(value) || 0).toLocaleString('ko-KR');
}

function pressInTable(selector: string): boolean {
  const button = document.querySelector<HTMLElement>(selector);
  button?.click();
  return button !== null;
}

function panel(key: Tab, count: number, cards: Element[], whenEmpty: string): HTMLElement {
  showCount(key, count);
  const box = document.createElement('div');
  box.className = 'wdps-panel';
  box.dataset.psPanel = key;
  if (count) box.append(...cards);
  else setHtml(box, html`<div class="wdps-empty">${whenEmpty}</div>`);
  return box;
}

function couponText({ coupon_type: type, coupon_value: value }: Product): string {
  if (!(Number(value) > 0)) return '';
  if (type === 'percentage') return `쿠폰 할인율 ${value}%`;
  return type === 'fixed' ? `쿠폰 고정 ${won(value)}원` : '';
}

function priceChips(product: Product): Html {
  return product.pricing_type === '1m'
    ? html`<span class="wdps-chip">1m</span><span class="wdps-chip wdps-chip--price">1m <b>${won(product.price_1m)}원</b></span>`
    : html`<span class="wdps-chip">30cm</span><span class="wdps-chip wdps-chip--price">30cm <b>${won(product.price_30cm)}원</b> · 1cm <b>${won(product.price_1cm)}원</b></span>`;
}

function productCard(product: Product): HTMLElement {
  const coupon = couponText(product);
  const card = document.createElement('div');
  card.className = 'wdps-card';
  setHtml(card, html`
    <div class="wdps-card__top"><div class="wdps-card__name">${product.name}</div>
    <div class="wdps-card__acts">
    <button type="button" class="wdps-act" data-ps-edit-product="${product.id}" aria-label="수정">✏</button>
    <button type="button" class="wdps-act wdps-act--del" data-ps-del-product="${product.id}" aria-label="삭제">🗑</button>
    </div></div>
    <div class="wdps-chips">${product.category ? html`<span class="wdps-chip">${product.category}</span>` : NOTHING}${priceChips(product)}${coupon ? html`<span class="wdps-chip wdps-chip--coupon">${coupon}</span>` : NOTHING}</div>`);
  const same = `[data-product-id="${product.id}"]`;
  card.querySelector('[data-ps-edit-product]')!.addEventListener('click', () => {
    if (pressInTable(`.edit-product-btn${same}`)) openSheet('product', '제품 수정');
  });
  card.querySelector('[data-ps-del-product]')!.addEventListener('click', () => pressInTable(`.delete-product-btn${same}`));
  return card;
}

export function productPanel(): HTMLElement {
  const products = firstData<Product>('initial-products');
  return panel('product', products.length, products.map(productCard), "등록된 제품이 없습니다. 하단 '제품 추가'를 눌러주세요.");
}

function listRow(kind: 'option' | 'note', { group, item, place }: Row): Html {
  const mine = html`data-cat="${group.id}" data-opt="${item.id || ''}"${kind === 'note' ? html` data-idx="${place}"` : NOTHING}`;
  return html`
    <div class="wdps-row${kind === 'note' ? ' wdps-row--note' : ''}"><span class="wdps-row__name">${item.name}</span>
    ${kind === 'option' ? html`<span class="wdps-row__price">${won(item.price)}원</span>` : NOTHING}
    <span class="wdps-row__acts">
    <button type="button" class="wdps-act" data-ps-edit-${kind} ${mine} aria-label="수정">✏</button>
    <button type="button" class="wdps-act wdps-act--del" data-ps-del-${kind} ${mine} aria-label="삭제">🗑</button>
    </span></div>`;
}

/** 번호가 없는 옛 비고는 몇째 줄인지로 짝을 찾는다. */
function sameInTable({ group, item, place }: Row): string {
  const mine = item.id ? `[data-option-id="${item.id}"]` : `[data-option-index="${place}"]`;
  return `[data-category-id="${group.id}"]${mine}`;
}

const KINDS = {
  option: { icon: '📂', button: 'additional-option', title: '추가 옵션 수정', data: 'initial-categories', keep: (item: Item) => item.id, empty: "등록된 추가 옵션이 없습니다. 하단 '옵션 추가'를 눌러주세요." },
  note: { icon: '📝', button: 'notes-option', title: '비고 수정', data: 'initial-notes-categories', keep: (item: Item) => item.name, empty: "등록된 비고 카테고리가 없습니다. 하단 '비고 추가'를 눌러주세요." },
};

function groupCard(kind: 'option' | 'note', group: Group, rows: Row[]): HTMLElement {
  const { icon, button, title } = KINDS[kind];
  const card = document.createElement('div');
  card.className = 'wdps-group';
  setHtml(card, html`
    <div class="wdps-group__head"><span class="wdps-group__name">${icon} ${group.name} <span class="wdps-group__n">${rows.length}</span></span></div>
    ${rows.map((row) => listRow(kind, row))}`);
  card.querySelectorAll(`[data-ps-edit-${kind}]`).forEach((edit, index) => edit.addEventListener('click', () => {
    if (pressInTable(`.edit-${button}-btn${sameInTable(rows[index]!)}`)) openSheet(kind, title);
  }));
  card.querySelectorAll(`[data-ps-del-${kind}]`).forEach((remove, index) => remove.addEventListener('click', () => {
    pressInTable(`.delete-${button}-btn${sameInTable(rows[index]!)}`);
  }));
  return card;
}

export function listPanel(kind: 'option' | 'note'): HTMLElement {
  const { data, keep, empty } = KINDS[kind];
  const cards: HTMLElement[] = [];
  let count = 0;
  for (const group of firstData<Group | null>(data)) {
    if (!group?.options) continue;
    const rows = group.options.flatMap((item, place) => (item && keep(item) ? [{ group, item, place }] : []));
    if (!rows.length) continue;
    count += rows.length;
    cards.push(groupCard(kind, group, rows));
  }
  return panel(kind, count, cards, empty);
}
