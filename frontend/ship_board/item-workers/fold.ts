/** 태블릿에서 한 줄로 접힌 품목을 펼치고 다시 접는다. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';
import type { FindPerson } from './cells';
import { paintBtn } from './cells';
import { btns, fmt, holder, isItemCell, itemsOf } from './items';

/** 펼쳐 둔 줄과, 다시 접을 때 되돌릴 칸마다의 처음 모습. */
let folded: { row: HTMLElement; keep: [Element, string][] } | null = null;

const line = (text: string): Html => html`<div class="ship-iw-line">${text}</div>`;

const emptyButton = (k: number): Html =>
  html`<button type="button" class="ship-iw__btn" data-ship-worker-cell data-item-index="${k}"></button>`;

/** 분할시공 배지와 다른 차수 한 줄은 품목 줄 아래에 남긴다. */
function keepSplitMarks(product: Element, marks: NodeListOf<Element>): void {
  if (!marks.length) return;
  const cell = document.createElement('div');
  cell.className = 'spl-cell';
  cell.append(...marks);
  product.append(cell);
}

/** 접힌 줄이면 품목 줄로 펼치고 첫 품목 단추를 돌려준다. 아니면 받은 단추 그대로다. */
export function expand(button: HTMLElement, person: FindPerson): HTMLElement {
  const cell = holder(button);
  if (!cell || isItemCell(button) || !cell.closest('.foms-tablet-shipgrid-wrap')) return button;
  const row = cell.closest('tr');
  const product = row?.querySelector('.foms-tablet-shipgrid__product');
  const spec = row?.querySelector('.foms-tablet-shipgrid__spec');
  const items = itemsOf(cell);
  if (items.length < 2 || !row || !product || !spec) return button;
  folded = { row, keep: [product, spec, cell].map((part) => [part, part.innerHTML]) };
  const marks = product.querySelectorAll('.spl-b, .spl-note');
  setHtml(product, html`${items.map(({ name }) => line(name))}`);
  keepSplitMarks(product, marks);
  setHtml(spec, html`${items.map(({ units }) => line(units ? fmt(units) : '-'))}`);
  setHtml(cell, html`<div class="ship-iw">${items.map((_, k) => emptyButton(k))}</div>`);
  for (const made of btns(cell)) paintBtn(made, items, person, true);
  row.classList.add('is-items');
  return btns(cell)[0] ?? button;
}

/** 펼친 줄을 다시 접는다. 저장한 것이 있으면 곧 화면을 다시 받으니 그대로 둔다. */
export function foldBack(changed: boolean): void {
  if (folded && !changed && folded.row.isConnected) {
    for (const [part, first] of folded.keep) part.innerHTML = first;
    folded.row.classList.remove('is-items');
  }
  folded = null;
}
