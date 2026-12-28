/** 셈을 마친 칸의 글을 휴대폰 화면의 다른 자리에 그대로 보여 준다. */

export function calcText(id: string): string {
  return document.getElementById(id)?.textContent?.trim() ?? '';
}

/** 줄이 생기거나 없어질 때마다 부른다. */
export function watchRows(container: Element, changed: () => void, options: MutationObserverInit = {}): void {
  new MutationObserver(changed).observe(container, { childList: true, ...options });
}
