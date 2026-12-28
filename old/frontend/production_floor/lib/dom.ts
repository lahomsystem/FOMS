/** 화면 요소를 만들고 읽는 작은 도구. */

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string | null, text?: string | null): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text) node.textContent = text;
  return node;
}

export function button(cls: string, text: string, act?: string): HTMLButtonElement {
  const node = el('button', cls, text);
  node.type = 'button';
  if (act) node.setAttribute('data-pp-act', act);
  return node;
}

/** `node` 안에서 처음 찾은 요소의 글. 없으면 빈 글이다. */
export const readText = (node: Element, selector: string): string => (node.querySelector(selector)?.textContent ?? '').trim();

export const attr = (node: Element, name: string): string => node.getAttribute(name) ?? '';

/** 화면에 심어 둔 값을 읽는다. 비었거나 깨졌으면 `fallback` 이다. */
export function safeJsonParse<T>(value: string | null | undefined, fallback: T): T {
  const text = (value ?? '').trim();
  if (!text) return fallback;
  try {
    return (JSON.parse(text) as T | null) ?? fallback;
  } catch {
    return fallback;
  }
}
