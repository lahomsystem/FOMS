/** 화면 요소를 만들고 찾는 작은 도구. */

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string | null, text?: string | null): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}

/** 템플릿에 늘 있는 요소를 찾는다. */
export function byId<T extends HTMLElement = HTMLElement>(id: string): T {
  return document.getElementById(id) as T;
}

export function safeJsonParse<T>(value: string | null, fallback: T): T {
  try {
    return JSON.parse(value as string) as T;
  } catch {
    return fallback;
  }
}

/** 안에 든 것을 비우고 새로 채운다. */
export function fill(node: Element, children: readonly Node[] = []): void {
  node.textContent = '';
  children.forEach((child) => node.appendChild(child));
}
