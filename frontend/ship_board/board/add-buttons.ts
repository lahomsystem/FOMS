/** 칸을 누르면 숨어 있던 [+] 단추가 나온다. 한 번에 한 칸만 펼친다. */

const PLACES = ['.shipment-edit-list', '.shipment-address-block'];
const OPEN = 'show-add-actions';

/** `inside` 를 품은 칸은 그대로 두고 나머지를 접는다. */
export function closeAddButtons(inside: Element): void {
  for (const place of document.querySelectorAll(PLACES.map((name) => `${name}.${OPEN}`).join())) {
    if (!place.contains(inside)) place.classList.remove(OPEN);
  }
}

export function wireAddButtons(): void {
  if (!document.querySelector('.shipment-table')) return;
  for (const place of document.querySelectorAll(PLACES.join())) {
    place.addEventListener('click', ({ target }) => {
      if ((target as Element).closest('button, input, select')) return;
      closeAddButtons(place);
      place.classList.toggle(OPEN);
    });
  }
}
