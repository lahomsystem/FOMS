/** 화면 요소를 찾고 만드는 도우미. 글자는 늘 글자로만 넣어 HTML 로 읽히지 않게 한다. */

declare global {
  interface Window {
    /** 셸이 내놓는 화면 크기 배율. */
    fomsUiZoom?: () => number;
  }
}

const SVG_NS = 'http://www.w3.org/2000/svg';

type Child = Node | string;

/** 화면 크기 배율. 마우스 좌표는 보이는 크기이고 CSS 위치는 배율을 곱하기 전 크기라 나눠서 맞춘다. */
export function uiZoom(): number {
  return window.fomsUiZoom ? window.fomsUiZoom() : 1;
}

export function find<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T | null {
  return root.querySelector<T>(selector);
}

export function findAll<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T[] {
  return Array.from(root.querySelectorAll<T>(selector));
}

/** 누른 자리에서 위로 올라가며 맞는 요소를 찾는다. 단추 안의 글자를 눌러도 단추가 잡힌다. */
export function closestTo(event: Event, selector: string): HTMLElement | null {
  return event.target instanceof Element ? event.target.closest<HTMLElement>(selector) : null;
}

/** 요소 하나를 만든다. 내용은 글자이거나, 차례로 넣을 요소와 글자다. */
export function make<K extends keyof HTMLElementTagNameMap>(
  tag: K, className = '', content: string | readonly Child[] = '',
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (typeof content === 'string') node.textContent = content;
  else node.append(...content);
  return node;
}

/** SVG 요소 하나를 만든다. */
export function makeSvg<K extends keyof SVGElementTagNameMap>(
  tag: K, attributes: Record<string, string | number>, content: string | readonly Child[] = '',
): SVGElementTagNameMap[K] {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
  if (typeof content === 'string') node.textContent = content;
  else node.append(...content);
  return node;
}

/** 자료에서 나온 폭 · 색을 CSS 변수나 속성으로 넣고 그 요소를 돌려준다. */
export function withStyle<T extends HTMLElement>(node: T, styles: Record<string, string>): T {
  for (const [name, value] of Object.entries(styles)) node.style.setProperty(name, value);
  return node;
}

/** 안에 든 것을 비우고 새로 채운다. replaceChildren 은 크롬 86 부터 있어 쓰지 않는다. */
export function fill(box: Element | null, ...children: Child[]): void {
  if (!box) return;
  box.textContent = '';
  box.append(...children);
}

export function setText(node: Element | null, text: string): void {
  if (node) node.textContent = text;
}

/** 화면에서 감추거나 다시 보인다. */
export function setHidden(node: Element | null, hidden: boolean): void {
  node?.classList.toggle('s-hidden', hidden);
}

/** 표 머리 한 줄. */
export function tableHead(titles: readonly string[]): HTMLTableSectionElement {
  return make('thead', '', [make('tr', '', titles.map((title) => make('th', '', title)))]);
}

/** 표 한 줄. */
export function tableRow(cells: readonly string[]): HTMLTableRowElement {
  return make('tr', '', cells.map((cell) => make('td', '', cell)));
}
