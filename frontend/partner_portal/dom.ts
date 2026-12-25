/** 요소를 만들고 찾는다. 글은 늘 글자로만 넣어 HTML 로 읽히지 않게 한다. */

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, className?: string | null, text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

/** 틀에 늘 있는 자리를 찾는다. */
export function need<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T {
  return root.querySelector(selector) as T;
}
