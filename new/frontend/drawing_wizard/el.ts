/** 화면 조각 하나를 만든다. 글은 글자 그대로 들어가 태그로 읽히지 않는다. */
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string | number | null): HTMLElementTagNameMap[K] {
  const n = document.createElement(tag);
  if (cls) { n.className = cls; }
  if (text != null) { n.textContent = String(text); }
  return n;
}
