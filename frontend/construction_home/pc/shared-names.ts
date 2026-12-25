/**
 * 주문 상세 묶음과 함께 쓰는 이름 두 개를 window 에 건다.
 * 그 묶음은 /erp/ 화면마다 늦게 실리고, 펼친 줄을 `loadOrderDetail` 이라는 이름으로 그린다. 이름은 나중에 건 쪽이 가져간다.
 * 그래서 주소로 바로 연 화면에서는 주문 묶음이 상세와 첨부 창을 그리고, 셸로 옮겨 온 화면에서는 이 화면이 그린다.
 */
import { stopWhenRemoved } from '../../shell/screen';

type Opener = (orderId: number) => unknown;
type Name = 'loadOrderDetail' | 'openAttachmentsPreview';

/** 이 화면이 건 함수. 떠날 때 돌려줄 앞 주인을 함께 적어 둔다. */
type Borrowed = Opener & { before?: Opener | undefined };

type Names = Partial<Record<Name, Borrowed>>;

const names = (): Names => window as unknown as Names;

/** 이름을 걸고, 누를 때마다 지금 그 이름을 가진 쪽을 부르는 함수를 준다. 화면을 떠나면 앞 주인에게 돌려준다. */
export function shareName(root: HTMLElement, name: Name, open: Opener): (orderId: number) => Promise<void> {
  const page = names();
  const current = page[name];
  // 셸이 이 화면을 다시 끼우면 앞 화면이 건 것이 아직 남아 있을 수 있다. 그때는 그 앞의 주인을 이어받는다.
  const before = current && 'before' in current ? current.before : current;
  const ours: Borrowed = Object.assign((orderId: number) => open(orderId), { before });
  page[name] = ours; // 주문 묶음이 이 이름으로 부른다
  stopWhenRemoved(root, [() => {
    if (page[name] !== ours) return;
    if (before) page[name] = before;
    else Reflect.deleteProperty(page, name);
  }]);
  return async (orderId) => { await (page[name] ?? ours)(orderId); };
}
