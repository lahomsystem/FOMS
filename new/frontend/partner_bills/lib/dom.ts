/** 요소와 단추를 만든다. 글은 늘 글자로만 넣어 HTML 로 읽히지 않게 한다. */

export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K, className?: string | null, text?: string | number | null,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = String(text);
  return node;
}

export function button(className: string | null, text: string, label?: string): HTMLButtonElement {
  const b = el('button', className, text);
  b.type = 'button';
  if (label) b.setAttribute('aria-label', label);
  return b;
}

/** 틀에 늘 있는 자리를 찾는다. */
export function part<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T {
  return root.querySelector(selector) as T;
}
