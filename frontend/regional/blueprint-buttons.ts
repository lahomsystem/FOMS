/** 주문 줄의 도면 단추. `data-regional-blueprint` 에 적힌 주문의 도면을 연다. */
import { openBlueprint } from '../shell/bridges/blueprint';

/** 화면 뿌리에 단다. 뿌리와 함께 사라져 거둘 것이 없다. */
export function startBlueprintButtons(root: HTMLElement): void {
  root.addEventListener('click', ({ target }) => {
    if (!(target instanceof Element)) return;
    const orderId = target.closest<HTMLElement>('[data-regional-blueprint]')?.dataset.regionalBlueprint;
    if (orderId) openBlueprint(Number(orderId));
  });
}
