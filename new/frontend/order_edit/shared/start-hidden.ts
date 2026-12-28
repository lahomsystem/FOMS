/** 처음에 숨겨 둔 자리를 켤 수 있게 한다. 켜고 끄는 것은 부르는 쪽이 style.display 로 한다. */
const START_HIDDEN = 'order-tab-start-hidden';

export function freeStartHidden(el: Element): void {
  if (el.classList.contains(START_HIDDEN)) el.classList.remove(START_HIDDEN);
}
