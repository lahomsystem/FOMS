/** 찾는 말이 없는 줄을 숨기고, 알림이 짚은 주문 줄로 옮겨 간다. */
import { part } from '../lib/dom';
import { norm } from './rows';

const searchBox = (root: HTMLElement): HTMLInputElement => part<HTMLInputElement>(root, '[data-ps-search]');

export function applySearch(root: HTMLElement): void {
  const q = norm(searchBox(root).value);
  const rows = root.querySelectorAll<HTMLElement>('tr[data-ps-q]');
  let shown = 0;
  rows.forEach(function (tr) {
    tr.hidden = !!q && String(tr.getAttribute('data-ps-q')).indexOf(q) < 0;
    if (!tr.hidden) shown += 1;
  });
  part(root, '[data-ps-search-count]').textContent = q ? shown + '건 찾음' : '';
}

/** 발행 대기 줄을 먼저 찾고, 없으면 다른 표에서 찾는다. 처음 한 번만 한다. 발행한 뒤 다시 그릴 때는 건드리지 않는다. */
export function focusOrder(root: HTMLElement): void {
  const id = String(root.getAttribute('data-ps-focus-order') || '').replace(/\D/g, '');
  if (!id || root.dataset.psFocused) return;
  root.dataset.psFocused = '1';
  const found = root.querySelector('[data-ps-pending] tr[data-ps-order="' + id + '"]') || root.querySelector('tr[data-ps-order="' + id + '"]');
  if (!found) {
    searchBox(root).value = '#' + id;
    applySearch(root);
    return;
  }
  found.classList.add('foms-ps__focus');
  const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  found.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
}
