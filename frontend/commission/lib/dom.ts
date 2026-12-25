/** 화면 요소를 찾고 만드는 도우미. 글자는 늘 글자로만 넣어 HTML 로 읽히지 않게 한다. */

type Child = Node | string;

export function find<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T | null {
  return root.querySelector<T>(selector);
}

/** 템플릿이 늘 그려 두는 요소를 찾는다. 없으면 템플릿과 스크립트가 어긋난 것이라 멈춘다. */
export function need<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T {
  const node = root.querySelector<T>(selector);
  if (!node) throw new Error(`화면에 ${selector} 이(가) 없습니다.`);
  return node;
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

/** 안에 든 것을 비우고 새로 채운다. replaceChildren 은 크롬 86 부터 있어 쓰지 않는다. */
export function refill(node: Element, children: readonly Child[]): void {
  node.textContent = '';
  node.append(...children);
}
