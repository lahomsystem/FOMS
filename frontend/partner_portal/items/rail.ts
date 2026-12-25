/**
 * 제품 항목의 왼쪽 목록. 넓은 화면에서는 고른 항목 하나만 펼치고, 휴대폰에서는 카드를 모두 보인다.
 * 직원 주문 화면의 CSS(erp-items-master-detail.css)를 함께 쓰므로 클래스 이름도 그쪽 것이다.
 */
import { el, need } from '../statement/dom';
import type { ItemsChanged } from './items';

const NO_NAME = '미입력';

function valueOf(root: Element, selector: string): string {
  return root.querySelector<HTMLInputElement>(selector)?.value.trim() ?? '';
}

function nameOf(card: Element): string {
  return valueOf(card, '[data-k="product_name"]');
}

/** 규격 한 줄의 가로 · 깊이 · 높이. */
function sizesOf(row: Element): string[] {
  return ['spec_width', 'spec_depth', 'spec_height'].map((key) => valueOf(row, `[data-s="${key}"]`));
}

function firstSpec(card: Element): string {
  const row = card.querySelector('.pp-spec');
  return row ? sizesOf(row).filter(Boolean).join('×') : '';
}

function summaryLine(card: Element, index: number): string {
  const spec = Array.from(card.querySelectorAll('.pp-spec'), (row) => sizesOf(row).map((size) => size || '-').join(' × ')).join(' / ');
  return `${index + 1}. ${nameOf(card) || NO_NAME}${spec && `  ${spec}`}`;
}

/** 목록의 한 줄. 찾는 글이 제품명에 없으면 감춘다. */
function buildRow(card: Element, index: number, selected: boolean, query: string): HTMLElement {
  const name = nameOf(card);
  const row = el('div', 'rail-item');
  row.classList.toggle('is-selected', selected);
  row.classList.toggle('is-filtered-out', !name.toLowerCase().includes(query));
  row.classList.toggle('rail-item--ghost', !name);
  row.setAttribute('role', 'option');
  row.setAttribute('aria-selected', String(selected));
  row.appendChild(el('span', 'rail-item__index', String(index + 1)));
  const main = row.appendChild(el('div', 'rail-item__main'));
  main.appendChild(el('span', 'rail-item__name', name || NO_NAME));
  main.appendChild(el('span', 'rail-item__spec', firstSpec(card)));
  return row;
}

class Rail {
  private readonly wide = window.matchMedia('(min-width: 768px)');
  private readonly shell: HTMLElement;
  private readonly items: HTMLElement;
  private readonly search: HTMLInputElement;
  private selected = 0;

  constructor(shell: HTMLElement, items: HTMLElement) {
    this.shell = shell;
    this.items = items;
    this.search = need<HTMLInputElement>(shell, '[data-pp-rail-search]');
  }

  private cards(): HTMLElement[] {
    return Array.from(this.items.querySelectorAll<HTMLElement>('.pp-item'));
  }

  private select(index: number): void {
    this.selected = index;
    this.render();
  }

  private render(): void {
    const cards = this.cards();
    const list = need(this.shell, '[data-pp-rail-list]');
    const query = this.search.value.trim().toLowerCase();
    this.selected = Math.max(0, Math.min(this.selected, cards.length - 1));
    list.textContent = '';
    cards.forEach((card, i) => {
      const selected = i === this.selected;
      card.classList.toggle('erp-item-row--md-hidden', this.wide.matches && !selected);
      list.appendChild(buildRow(card, i, selected, query)).addEventListener('click', () => this.select(i));
    });
    need(this.shell, '[data-pp-rail-count]').textContent = String(cards.length);
    need(this.shell, '[data-pp-rail-pos]').textContent = cards.length ? `${this.selected + 1} / ${cards.length}` : '0 / 0';
  }

  private summary(): void {
    window.alert(this.cards().map(summaryLine).join('\n') || '제품 항목이 없습니다.');
  }

  private onItemsChanged(added: HTMLElement | null): void {
    this.select(added ? this.cards().indexOf(added) : this.selected);
  }

  private onClick(target: Element): void {
    if (target.closest('[data-pp-rail-prev]')) this.select(this.selected - 1);
    if (target.closest('[data-pp-rail-next]')) this.select(this.selected + 1);
    if (target.closest('[data-pp-rail-summary]')) this.summary();
  }

  private onKey(event: KeyboardEvent): void {
    if (!this.wide.matches || !event.ctrlKey || (event.key !== 'ArrowUp' && event.key !== 'ArrowDown')) return;
    event.preventDefault();
    this.select(this.selected + (event.key === 'ArrowUp' ? -1 : 1));
  }

  bind(): void {
    this.items.addEventListener('pp:items-changed', (event) => this.onItemsChanged((event as CustomEvent<ItemsChanged>).detail.added));
    this.items.addEventListener('input', (event) => {
      if ((event.target as Element).matches('[data-k="product_name"], [data-s]')) this.render();
    });
    this.search.addEventListener('input', () => this.render());
    this.shell.addEventListener('click', (event) => this.onClick(event.target as Element));
    document.addEventListener('keydown', (event) => this.onKey(event));
    this.wide.addEventListener('change', () => this.render());
    this.render();
  }
}

/** 제품 항목이 있는 화면에서 한 번만 부른다. */
export function bindRail(): void {
  const shell = document.querySelector<HTMLElement>('[data-pp-items-md]');
  const items = shell?.querySelector<HTMLElement>('[data-pp-items]');
  if (shell && items) new Rail(shell, items).bind();
}
