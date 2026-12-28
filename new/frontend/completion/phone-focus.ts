/** 폰에서 알림을 눌러 들어오면 목록은 평소대로 두고 그 집의 사진 창을 바로 연다. */
import { firstPhotoKind } from './lib/orders';
import type { Order } from './lib/types';
import { openViewer } from './viewer';

/** CSS 가 폰 목록을 보이는 조건과 같다. */
const PHONE_SCREEN = '(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))';

export function isPhoneScreen(): boolean {
  return window.matchMedia(PHONE_SCREEN).matches;
}

interface AlertVisit {
  focusId: string;
  /** 내 것만 보기. 꺼져 있으면 빈 글자. */
  mine: string;
  /** 알림으로 왔다고 알리면 서버가 협력사 거르기를 쉰다. */
  fromAlert: boolean;
}

/** 주문이 없거나 볼 권한이 없으면 창 없이 목록만 남는다. */
export async function openAlertOrder(root: HTMLElement, { focusId, mine, fromAlert }: AlertVisit): Promise<void> {
  const params = new URLSearchParams({ focus_order: focusId });
  if (mine) params.set('mine', mine);
  if (fromAlert) params.set('from_alert', '1');
  try {
    const response = await fetch(`/api/orders/completion?${params}`, { credentials: 'same-origin' });
    const reply = await response.json() as { success?: boolean; orders?: Order[] } | null;
    const order = reply?.success ? reply.orders?.[0] : undefined;
    // 답을 기다리는 사이 다른 화면으로 갔으면 그 위에 창을 띄우지 않는다.
    if (order && root.isConnected) openViewer(order, firstPhotoKind(order), 0);
  } catch (error) {
    console.error('completion focus load error', error);
  }
}
