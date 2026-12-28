/** 태블릿에서 접힌 제품명을 누르면 품목 줄로 펼치고, 펼친 제품명을 다시 누르면 접는다. */
import type { FindPerson } from '../item-workers/cells';
import { expand } from '../item-workers/fold';
import { close } from '../item-workers/panel';
import { listenOnDocument, pressFirst } from '../lib/listen';
import type { BoardPerson } from './name-people';
import { listIn, nameOf } from './name-people';

/** 이름판 자료에 없는 사람은 색 없이 그린다. */
function personOf(row: Element): FindPerson {
  const people = listIn<BoardPerson>(row.closest('[data-ship-people]'), 'data-ship-people');
  return (name) => people.find((person) => nameOf(person) === name.trim()) ?? { color_index: 0 };
}

const collapse = (): void => close(false);

/** 펼친 제품명 칸을 통째로 다시 접는 단추로 만든다. 줄 안의 단추를 누르면 세부 창이 열리지 않는다. */
function makeCollapsible(product: Element): void {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'foms-tablet-shipgrid__pname is-open';
  button.setAttribute('data-ship-collapse', '');
  button.setAttribute('aria-expanded', 'true');
  button.setAttribute('aria-label', '제품 줄 접기');
  button.append(...product.childNodes);
  product.append(button);
}

function onExpand(pressed: Element): void {
  const row = pressed.closest('tr');
  const cell = row?.querySelector<HTMLElement>('td[data-items] [data-ship-worker-cell]');
  if (!row || !cell) return;
  collapse();
  expand(cell, personOf(row));
  const product = row.querySelector('.foms-tablet-shipgrid__product');
  if (row.classList.contains('is-items') && product) makeCollapsible(product);
}

export function startExpand(root: HTMLElement): void {
  listenOnDocument(root, {
    click: ({ target }) => {
      if (target instanceof Element) pressFirst(target, { '[data-ship-expand]': onExpand, '[data-ship-collapse]': collapse });
    },
  });
}
