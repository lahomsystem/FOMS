/** '오늘 끝낸 제품' 자리를 그린다. 한 창에 하나만 있고, 새로 그리면 앞의 것을 치운다. */

/** 서버가 준 남은 제품 하나. */
export interface VisitItem {
  ref?: string | number | null;
  name?: string | null;
  /** 이 방문이 그 제품의 마지막 시공일이라 미리 골라 둔다. */
  precheck?: boolean;
  /** 뒤에 남은 마지막 시공일. "11/17" 꼴이다. */
  last_label?: string | null;
}

export const SECTION_SEL = '[data-foms-visit-items]';
export const CHECK_SEL = 'input[data-foms-visit-item]';
export const LOADING = 'data-foms-visit-items-loading';
export const FAILED = 'data-foms-visit-items-failed';

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

function itemRow(item: VisitItem): HTMLElement {
  const label = el('label', 'foms-visit-items__row');
  const box = document.createElement('input');
  box.type = 'checkbox';
  box.className = 'foms-visit-items__box';
  box.setAttribute('data-foms-visit-item', '');
  box.value = String(item.ref || '');
  box.checked = Boolean(item.precheck);
  label.append(box, el('span', 'foms-visit-items__name', String(item.name || '')));
  if (!item.precheck && item.last_label) label.append(el('span', 'foms-visit-items__later', `${item.last_label} 시공 남음`));
  return label;
}

/** `anchor` 바로 뒤에 넣는다. 그 자리가 없으면 창 끝에 붙인다. */
function place(host: HTMLElement, anchor: Element | null, section: HTMLElement): void {
  if (anchor?.parentNode) anchor.parentNode.insertBefore(section, anchor.nextSibling);
  else host.appendChild(section);
}

function shell(): HTMLElement {
  const section = el('section', 'foms-visit-items');
  section.setAttribute('data-foms-visit-items', '');
  section.setAttribute('aria-label', '오늘 끝낸 제품');
  section.append(el('div', 'foms-visit-items__title', '오늘 끝낸 제품'));
  return section;
}

export function removeVisitItems(host: HTMLElement): void {
  host.querySelector(SECTION_SEL)?.remove();
}

/** 고를 수 있는 제품 목록. */
export function renderItems(host: HTMLElement, anchor: Element | null, items: readonly VisitItem[], onChange: () => void): void {
  removeVisitItems(host);
  const section = shell();
  section.append(...items.map(itemRow));
  section.addEventListener('change', (event) => {
    if ((event.target as Element).matches(CHECK_SEL)) onChange();
  });
  place(host, anchor, section);
}

/** 읽는 동안 보이는 자리. 이 자리가 있으면 완료 단추를 누를 수 없다. */
export function renderLoading(host: HTMLElement, anchor: Element | null): void {
  removeVisitItems(host);
  const section = shell();
  section.setAttribute(LOADING, '');
  section.append(el('div', 'foms-visit-items__loading', '제품 목록을 읽는 중이에요'));
  place(host, anchor, section);
}

/** 목록을 못 읽었을 때 보이는 자리. 이 자리가 있어도 완료 단추를 누를 수 없다. */
export function renderRetry(host: HTMLElement, anchor: Element | null, onRetry: () => void): void {
  removeVisitItems(host);
  const section = shell();
  section.setAttribute(FAILED, '');
  const line = el('div', 'foms-visit-items__failed', '제품 목록을 못 읽었어요 ');
  const button = el('button', 'foms-visit-items__retry', '다시 읽기');
  button.type = 'button';
  button.addEventListener('click', (event) => {
    event.preventDefault();
    onRetry();
  });
  line.append(button);
  section.append(line);
  place(host, anchor, section);
}
