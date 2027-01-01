/**
 * 줄을 새로 그리거나 누른 단추를 꺼도 키보드로 쓰던 자리를 지킨다.
 * 초점이 창 밖으로 빠지면 부트스트랩이 Esc 를 듣지 못해 창이 닫히지 않는다.
 */

/** 꺼지거나 사라져 잠시 창에 맡겨 둔 자리. */
let held: HTMLElement | null = null;

/** 새로 그린 창에서 같은 일을 하는 자리. 누락 까닭은 다시 그리면 접히므로 펴는 단추로 간다. */
function sameSpot(sheet: Element, node: HTMLElement): HTMLElement | null {
  if (node.isConnected) return node;
  const row = node.closest<HTMLElement>('.foms-packing-row');
  if (row) {
    const keyOf = ({ dataset }: HTMLElement) => dataset.key ?? dataset.pfKey;
    const again = Array.from(sheet.querySelectorAll<HTMLElement>('.foms-packing-row')).find((li) => keyOf(li) === keyOf(row));
    return again?.querySelector<HTMLElement>(node.matches('.foms-packing-row__check') ? '.foms-packing-row__check' : '.foms-packing-row__issue-btn') ?? null;
  }
  const { pfLoad } = node.dataset;
  if (pfLoad) return sheet.querySelector<HTMLElement>(`[data-pf-load="${pfLoad}"]`);
  const name = node.getAttribute('name');
  return sheet.querySelector<HTMLElement>(`[data-pf-add] ${name ? `[name="${name}"]` : '[type="submit"]'}`);
}

/** 쓰던 자리로 돌아간다. 그 자리를 쓸 수 없으면 창에 두고, 다시 쓸 수 있게 되면 돌아가도록 기억한다. */
function settle(sheet: HTMLElement, node: HTMLElement | null): void {
  const spot = node && sameSpot(sheet, node);
  const usable = spot && !spot.matches(':disabled') && !spot.closest('.d-none');
  held = usable ? null : node;
  (usable ? spot : sheet).focus({ preventScroll: true });
}

/** 창 안에 초점이 있을 때만 지킨다. 창을 닫았거나 다른 곳으로 옮겼으면 초점을 빼앗지 않는다. */
export function keepFocus(sheet: HTMLElement, draw: () => void): void {
  const active = document.activeElement as HTMLElement | null;
  const isInside = sheet.contains(active);
  const node = active === sheet ? held : active;
  draw();
  if (isInside) settle(sheet, node);
}

/** 누른 단추를 끄기 바로 전에 부른다. 꺼진 단추에서는 초점이 빠진다. */
export function holdFocus(sheet: HTMLElement | null, button: HTMLElement | null): void {
  if (!sheet || !button || document.activeElement !== button) return;
  held = button;
  sheet.focus({ preventScroll: true });
}

/** 다른 주문을 열 때 앞 주문에서 쓰던 자리를 잊는다. */
export function forgetFocus(): void {
  held = null;
}
