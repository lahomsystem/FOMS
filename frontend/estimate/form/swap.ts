/** 고르는 칸과 직접 적는 칸을 한 자리에 두고 번갈아 보인다. */

/** 휴대폰과 태블릿 화면이 칸의 `style` 을 보고 어느 쪽인지 알아내므로 클래스와 함께 적는다. */
function show(element: HTMLElement, shown: boolean): void {
  element.style.setProperty('display', shown ? 'block' : 'none', 'important');
  element.classList.toggle('d-none', !shown);
}

export function showSelect(select: HTMLElement, written: HTMLElement, choosing: boolean): void {
  show(select, choosing);
  show(written, !choosing);
}

export function isShown(element: HTMLElement): boolean {
  return element.style.display !== 'none';
}
