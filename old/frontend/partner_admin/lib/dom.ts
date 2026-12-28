/** 요소를 만든다. 글은 늘 글자로만 넣어 HTML 로 읽히지 않게 한다. */

export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K, className?: string | null, text?: string | number | null,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = String(text);
  return node;
}
