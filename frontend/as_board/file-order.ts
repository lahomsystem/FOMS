/** 올리기 전의 사진 차례를 정하는 칸을 자리마다 하나씩 붙여 둔다. */
import { fileOrderMaker, type FileOrder } from './outside';

const orders = new WeakMap<Element, FileOrder>();

/** 자리에 붙은 차례 칸. 아직 없으면 붙이고, 붙일 도구가 없으면 null 이다. */
export function fileOrderIn(owner: Element | null, boxSelector: string): FileOrder | null {
  if (!owner) return null;
  const ready = orders.get(owner);
  if (ready) return ready;
  const box = owner.querySelector(boxSelector);
  const order = box ? fileOrderMaker()?.mount(box, {}) : null;
  if (!order) return null;
  orders.set(owner, order);
  return order;
}
