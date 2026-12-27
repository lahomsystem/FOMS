/** 공용 스크립트가 window 에 걸어 둔 함수를 읽는다. 주문 상세를 그리는 여러 화면이 함께 쓰는 것이라 여기서 다시 만들지 않는다. */
import { Html } from '../../shell/html';
import { ask } from '../../shell/hub';

/** 주문에 붙은 파일 하나. */
export interface Attachment {
  id?: number | string;
  filename?: string;
  file_type?: string;
  category?: string;
  small_url?: string;
  mid_url?: string;
  thumbnail_view_url?: string;
  view_url?: string;
  download_url?: string;
  can_delete?: boolean;
}

/** 함께 비울 값들과, 상세 칸의 id 앞부분. */
interface Runtime {
  cache: Record<string, Attachment[]>;
  loadGen: Record<string, number>;
  containerPrefix: string;
}

type OpenRecord = (record: Attachment, list: readonly Attachment[], index: number) => void;

/** 제품이 여럿일 때 왼쪽 목록에서 골라 보는 틀. 카드는 HTML 글로 주고받는다. */
interface ItemsFrame {
  render(items: readonly object[], cards: readonly string[]): string;
  nav(index: number, total: number): string;
}

interface CountBadge {
  subscribe?(name: string, listener: (count: number) => void): void;
  startPolling(): void;
}

function shared<T>(name: string): T {
  const found = ask<T>(name);
  if (!found) throw new Error(`공용 스크립트의 ${name} 을 찾지 못했습니다.`);
  return found;
}

/** 답의 모양이 여러 가지라 목록만 꺼낸다. */
export function readAttachments(answer: unknown): Attachment[] {
  return shared<(answer: unknown) => Attachment[]>('parseAttachmentsPayload')(answer);
}

/** 상세 아래의 작은 그림 줄. 누르면 크게 보는 것까지 공용 스크립트가 맡는다. */
export function thumbStrip(orderId: number, list: readonly Attachment[]): Html {
  return new Html(shared<(orderId: number, list: readonly Attachment[]) => string>('buildMainAttachThumbsHtml')(orderId, list));
}

/** 읽어 둔 첨부를 버려, 상세를 다시 펼치면 새로 읽게 한다. */
export function forgetDetail(orderId: number, runtime: Runtime): void {
  ask<(orderId: number, runtime: Runtime) => void>('invalidateOrderDetailRuntimeState')?.(orderId, runtime);
}

export const recordOpener = (): OpenRecord | null => ask<OpenRecord>('fomsOpenAttachmentPreviewFromRecord');
export const itemsFrame = (): ItemsFrame | null => ask<ItemsFrame>('FomsOrderItemsMD');
export const countBadge = (): CountBadge | null => ask<CountBadge>('FOMSNotificationBadge');
