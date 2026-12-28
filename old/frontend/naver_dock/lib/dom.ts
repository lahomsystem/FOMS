/** 화면 조각과 돈 글씨를 만드는 작은 도구. */

/** 원본에서 온 글은 모두 여기로 넣는다. 글자로만 들어가므로 태그가 섞여 있어도 화면이 깨지지 않는다. */
export function el(tag: string, className = '', text?: string | null): HTMLElement {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

export function button(className: string, text: string): HTMLButtonElement {
  const node = el('button', className, text) as HTMLButtonElement;
  node.type = 'button';
  return node;
}

export function formatAmount(amount: number): string {
  return amount.toLocaleString('ko-KR') + '원';
}
