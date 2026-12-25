/** 상차지 단추를 찾고, 지금 값을 읽고, 칠한다. */

/** 두 곳에서 나눠 싣는 제품의 값. [1]과 [2]가 함께 켜진다. */
export const BOTH = 12;

/** 제품 참조마다 싣는 곳. 1공장은 1, 2공장은 2, 두 곳은 12 다. */
export type Loads = Record<string, number>;

export const PICK = '[data-load-pick]';
export const BOTH_BUTTON = '[data-load-both]';
export const ALL_BUTTON = '[data-load-all]';

export const all = (selector: string, root: ParentNode = document): HTMLElement[] =>
  Array.from(root.querySelectorAll<HTMLElement>(selector));

/** 그 주문의 요소를 찾는 선택자. 뒤에 다른 조건을 붙이면 저마다 하나씩 찾는다. */
export function ofOrder(orderId: string, ...extras: string[]): string {
  const order = `[data-order-id="${orderId.replace(/"/g, '')}"]`;
  return extras.length ? extras.map((extra) => order + extra).join(', ') : order;
}

export const orderOf = (element: Element): string => element.getAttribute('data-order-id') ?? '';
export const refOf = (button: Element): string => button.getAttribute('data-load-ref') ?? '';
export const refsOf = (button: Element): string[] => (button.getAttribute('data-load-refs') ?? '').split(',').filter(Boolean);
export const placeOf = (button: Element): number => Number(button.getAttribute('data-load-val'));

export const isOn = (button: Element): boolean => button.getAttribute('aria-pressed') === 'true';

export function turn(button: Element, on: boolean): void {
  button.setAttribute('aria-pressed', String(on));
}

/** 제품 하나의 [1][2] 묶음. */
export const groupOf = (button: Element): ParentNode => button.closest('.ship-load') ?? button.parentNode ?? button;

/** 누를 때마다 저장하지 않고 모아 두는 칸인지 본다. 휴대폰 세부 창이 그렇다. */
export function isStaged(button: Element): boolean {
  const box = button.closest('[data-load-mode]');
  if (box) return box.getAttribute('data-load-mode') === 'staged';
  return button.closest('[data-load-size]')?.getAttribute('data-load-size') === 'phone';
}

export const boxOf = (button: Element): ParentNode => button.closest('[data-load-mode]') ?? button.closest('[data-order-id]') ?? document;

export function paint(button: Element, load: number): void {
  turn(button, load === BOTH || (!button.hasAttribute('data-load-both') && placeOf(button) === load));
}

/** 제품 하나의 단추를 모두 칠한다. */
export function paintItem(box: ParentNode, ref: string, load: number): void {
  for (const button of all(`${PICK}, ${BOTH_BUTTON}`, box)) if (refOf(button) === ref) paint(button, load);
}

/** 제품마다 지금 값. 아무것도 켜지 않은 제품은 0 이다. 같은 제품이 여러 번 나오면 처음 묶음만 본다. */
export function valsOf(root: ParentNode, orderId?: string): Loads {
  const loads: Loads = {};
  const groups = new Map<string, ParentNode>();
  for (const button of all(PICK, root)) {
    if (orderId !== undefined && orderOf(button) !== orderId) continue;
    const ref = refOf(button);
    const group = groups.get(ref) ?? groupOf(button);
    groups.set(ref, group);
    const now = loads[ref] ??= 0;
    if (group === groupOf(button) && isOn(button)) loads[ref] = now ? BOTH : placeOf(button);
  }
  return loads;
}

/** 들르는 공장. 두 곳에 싣는 제품은 1공장과 2공장에 모두 들른다. */
export function placesOf(loads: readonly number[]): number[] {
  return [1, 2].filter((place) => loads.some((load) => load === BOTH || load === place));
}
