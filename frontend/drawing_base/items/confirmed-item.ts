/** 주문 화면에서 제품 줄을 지우려 할 때, 도면이 확정된 제품이면 지우는 대신 취소 창을 연다. */
import { offer } from '../../shell/hub';
import { lastVersion } from './change-order';

interface Item {
  uid?: string;
  name?: string;
  product_name?: string;
  cancel?: unknown;
}

/** 부트스트랩 창은 누가 열었는지도 받는다. */
interface OpenedBy {
  show(opener: Element): void;
}

/** 다른 화면과 라이브러리가 전역에 둔 이름. 이 파일에서 쓰는 만큼만 적는다. */
const page = window as unknown as {
  /** 주문 화면이 마지막으로 읽은 주문 문서. */
  __erpLastStructuredData?: { drawing_status?: string; items?: unknown } | null;
  erpResolveCurrentOrderId?: () => string | number | null | undefined;
};

const isRecord = (value: unknown): value is object => Boolean(value) && typeof value === 'object';

function aliveItems(items: unknown): Item[] {
  if (!Array.isArray(items)) return [];
  return (items as unknown[]).filter((item): item is Item => isRecord(item) && !isRecord((item as Item).cancel));
}

/** 도면 작업실이 같은 문서에 떠 있으면 창이 둘일 수 있어 이 주문의 창만 찾는다. */
function modalOfThisOrder(): Element | null {
  const orderId = typeof page.erpResolveCurrentOrderId === 'function' ? String(page.erpResolveCurrentOrderId() || '') : '';
  return orderId ? document.querySelector(`#dwItemCancelModal[data-order-id="${orderId}"]`) : null;
}

/** 가로챘으면 참이다. 이번에 새로 넣은 줄과 이미 취소된 줄은 가로채지 않아 그냥 지워진다. */
function intercept(row: HTMLElement | null, opener: Element): boolean {
  const order = page.__erpLastStructuredData;
  if (!order || order.drawing_status !== 'CONFIRMED' || !row) return false;
  const uid = row.dataset?.itemUid || '';
  const alive = aliveItems(order.items);
  const mine = alive.find((item) => uid && item.uid === uid);
  if (!mine) return false;
  if (alive.length < 2) {
    window.alert('도면이 확정된 주문의 마지막 제품이에요. 제품을 지우지 말고 주문 취소로 처리해 주세요.');
    return true;
  }
  const modal = modalOfThisOrder();
  if (!modal || !window.bootstrap?.Modal) {
    window.alert('도면이 확정된 주문이라 제품을 바로 지울 수 없어요. 제품 취소 권한이 있는 분(CS · 영업 · 도면팀)에게 부탁해 주세요.');
    return true;
  }
  const version = lastVersion();
  if (version) modal.setAttribute('data-mutation-version', version);
  opener.setAttribute('data-item-cancel-uid', uid);
  opener.setAttribute('data-item-cancel-name', String(mine.product_name || mine.name || '제품').trim());
  const dialog: OpenedBy | undefined = window.bootstrap.Modal.getOrCreateInstance?.(modal);
  dialog?.show(opener);
  return true;
}

export function offerIntercept(): void {
  offer('fomsConfirmedItemRemoveIntercept', intercept, { forOldScripts: true });
}
