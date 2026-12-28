/** 두 고르기 창이 함께 쓰는 틀. 창 머리와 접었다 펴는 분류 묶음이다. 클래스 앞머리만 서로 다르다. */
import { html, setHtml } from '../../shell/html';

export type Prefix = 'wd-cat' | 'wd-madd';

export interface Shell {
  backdrop: HTMLElement;
  panel: HTMLElement;
  title: HTMLElement;
}

export interface Group {
  group: HTMLElement;
  header: HTMLButtonElement;
  list: HTMLElement;
}

/** 좁은 화면에서는 창이 아래에서 올라온다. */
export function isNarrow(): boolean {
  return !!window.matchMedia?.('(max-width: 991.98px)').matches;
}

export function element<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text?: string): HTMLElementTagNameMap[K] {
  const made = document.createElement(tag);
  made.className = className;
  if (text !== undefined) made.textContent = text;
  return made;
}

export function button(className: string, text: string, onClick?: () => void): HTMLButtonElement {
  const made = element('button', className, text);
  made.type = 'button';
  if (onClick) made.addEventListener('click', onClick);
  return made;
}

/** 바깥을 누르거나 ✕ 를 누르면 닫힌다. 화면에 붙이는 일은 속을 다 채운 쪽이 한다. */
export function createShell(prefix: Prefix, close: () => void): Shell {
  const backdrop = element('div', `${prefix}-backdrop`);
  backdrop.addEventListener('click', close);
  const panel = element('div', `${prefix}-panel`);
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-modal', 'true');
  const head = element('div', `${prefix}-panel__head`);
  const title = element('span', `${prefix}-panel__title`);
  const closeButton = button(`${prefix}-panel__close`, '✕', close);
  closeButton.setAttribute('aria-label', '닫기');
  head.append(title, closeButton);
  panel.append(head);
  return { backdrop, panel, title };
}

export function setPanelKind(panel: HTMLElement, prefix: Prefix, wide: 'dropdown' | 'modal'): void {
  panel.classList.toggle(`${prefix}-panel--sheet`, isNarrow());
  panel.classList.toggle(`${prefix}-panel--${wide}`, !isNarrow());
}

export function createGroup(prefix: Prefix, label: string | null | undefined, count: number): Group {
  const group = element('div', `${prefix}-group`);
  const header = button(`${prefix}-group__head`, '');
  setHtml(header, html`<span class="${prefix}-group__name">${label}</span><span class="${prefix}-group__meta"><span class="${prefix}-group__count">${count}개</span><span class="${prefix}-group__chev">▾</span></span>`);
  const list = element('div', `${prefix}-group__list`);
  group.append(header, list);
  return { group, header, list };
}

/** 펼친 높이를 적어 줘야 여닫는 움직임이 난다. */
export function setGroupOpen(group: HTMLElement, list: HTMLElement, open: boolean): void {
  group.classList.toggle('is-open', open);
  list.style.maxHeight = open ? `${list.scrollHeight}px` : '0px';
}
