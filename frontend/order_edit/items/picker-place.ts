/** 규격 창에 줄을 만들고 자리를 잡는다. */
import { positionSingle, single } from './pick-one';

export const PANEL_MARGIN = 8;
export const PANEL_GAP = 4;
export const PANEL_MIN_HEIGHT = 120;
export const PANEL_PREFERRED_MAX = 420;

export function isMobile() {
  return !!(window.matchMedia && window.matchMedia('(max-width: 991.98px)').matches);
}

export function makeOptRow(text: string, isSelected: boolean, onClick: () => void) {
  const row = document.createElement('button');
  row.type = 'button';
  row.className = 'wd-cat-opt' + (isSelected ? ' is-selected' : '');
  row.textContent = text;
  row.addEventListener('click', onClick);
  return row;
}

export function expandCatGroup(groupEl: HTMLElement, listEl: HTMLElement, open: boolean) {
  groupEl.classList.toggle('is-open', open);
  listEl.style.maxHeight = open ? listEl.scrollHeight + 'px' : '0px';
  if (single && single.panel.classList.contains('is-open')) {
    window.requestAnimationFrame(positionSingle);
  }
}

export function getScrollParents(el: HTMLElement | null): (HTMLElement | Window)[] {
  const parents: (HTMLElement | Window)[] = [];
  let node = el && el.parentElement;
  while (node && node !== document.documentElement) {
    const style = window.getComputedStyle(node);
    if (/(auto|scroll|overlay)/.test(style.overflowY) || /(auto|scroll|overlay)/.test(style.overflowX)) {
      parents.push(node);
    }
    node = node.parentElement;
  }
  parents.push(window);
  return parents;
}
