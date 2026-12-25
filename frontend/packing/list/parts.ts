/** 창을 찾고, 오류 글 · 불러오는 중 · 합계 · 배지를 그린다. */

interface Offcanvas {
  show(): void;
}

declare const bootstrap: { Offcanvas?: { getOrCreateInstance(element: Element): Offcanvas } } | undefined;

export function sheetEl(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-foms-packing-sheet]');
}

export function q<E extends HTMLElement = HTMLElement>(root: Element, sel: string): E | null {
  return root.querySelector<E>(sel);
}

export function getSheetInstance(el: Element): Offcanvas | null {
  if (typeof bootstrap === 'undefined' || !bootstrap.Offcanvas) return null;
  return bootstrap.Offcanvas.getOrCreateInstance(el);
}

export function setError(el: Element, message: string): void {
  const box = q(el, '[data-foms-packing-error]');
  if (!box) return;
  box.textContent = message;
  box.classList.toggle('d-none', !message);
}

export function span(className: string, text?: string): HTMLSpanElement {
  const node = document.createElement('span');
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function skeletonRow(): HTMLDivElement {
  const row = document.createElement('div');
  row.className = 'foms-packing-skeleton';
  row.setAttribute('aria-hidden', 'true');
  const lines = span('foms-packing-skeleton__lines');
  lines.appendChild(span('foms-packing-skeleton__sk foms-packing-skeleton__sk--a'));
  lines.appendChild(span('foms-packing-skeleton__sk foms-packing-skeleton__sk--b'));
  row.appendChild(span('foms-packing-skeleton__box'));
  row.appendChild(lines);
  return row;
}

function renderPackingSkeleton(loader: HTMLElement): void {
  loader.textContent = '';
  loader.setAttribute('role', 'status');
  loader.setAttribute('aria-label', '불러오는 중');
  for (let i = 0; i < 3; i++) loader.appendChild(skeletonRow());
  loader.appendChild(span('foms-packing-loading__text', '불러오는 중...'));
}

export function setLoading(el: Element, isLoading: boolean): void {
  const loader = q(el, '[data-foms-packing-loading]');
  if (!loader) return;
  loader.hidden = !isLoading;
  if (isLoading) renderPackingSkeleton(loader);
  else loader.textContent = '';
}

/** 창을 연 단추에 붙은 숫자를 고친다. */
export function updateBadge(trigger: Element | null, checked: number, total: number): void {
  if (!trigger) return;
  const badge = q(trigger, '[data-foms-packing-badge]');
  if (!badge) return;
  badge.textContent = checked + '/' + total;
  badge.hidden = total === 0;
  badge.classList.toggle('foms-packing-badge--done', total > 0 && checked === total);
}

export function renderSummary(el: Element, checked: number, total: number): void {
  const count = q(el, '[data-foms-packing-count]');
  if (count) count.textContent = checked + ' / ' + total;
  const done = q(el, '[data-foms-packing-done]');
  if (done) done.hidden = !(total > 0 && checked === total);
}
