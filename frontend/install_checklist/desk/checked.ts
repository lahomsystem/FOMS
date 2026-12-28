/** 기사님이 확인한 줄. 마법사를 열 때와, 저장하거나 전달한 뒤에 서버에서 새로 읽는다. */
import { getReply } from '../../shell/api';
import type { Row } from './rows';

interface SheetNews {
  /** 줄 id → 확인할 때의 글. */
  done: Record<string, { text: string }>;
  /** 고친 도면을 아직 전달하지 않아 기사님께 위치가 보이지 않는다. */
  place_hidden: boolean;
}

let bySheet: Record<string, SheetNews> = {};

/** 읽지 못하면 앞서 읽은 것을 그대로 둔다. 확인 표시는 참고로 보는 것이라 도면 작업을 막지 않는다. */
export async function readChecked(orderId: number | string): Promise<void> {
  const reply = await getReply<Record<string, SheetNews>>(`/api/orders/${orderId}/install-checklist`, () => '', '');
  if (reply.ok) bySheet = reply.data;
}

/** 확인한 뒤로 글을 고쳤으면 확인한 것으로 보지 않는다. */
export function isChecked(sheetId: string, row: Row): boolean {
  return bySheet[sheetId]?.done[row.id]?.text === row.text.trim();
}

export const isPlaceHidden = (sheetId: string): boolean => bySheet[sheetId]?.place_hidden ?? false;
