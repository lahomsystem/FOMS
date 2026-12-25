/** 주문 상세를 그릴 때 서버에서 받아 읽는 칸. 옛 주문에는 비어 있는 칸이 많다. */
import type { Attachment, DrawingFile } from './types';

export type Text = string | null;

export interface OrderItem {
  product_name?: Text;
  name?: Text;
  spec?: string | number | null;
  spec_width?: string | number | null;
  spec_depth?: string | number | null;
  spec_height?: string | number | null;
  price?: string | number | null;
  internal?: Text;
  color?: Text;
  option_detail?: Text;
  options?: Text;
  handle?: Text;
  misc?: Text;
  extra_input?: Text;
}

/** 제품 하나에 붙은 첨부는 몇 번째 제품인지 적혀 있다. */
export interface ItemAttachment extends Attachment {
  item_index?: number | string | null;
}

/** 담당자. 이름만 적힌 주문과, 이름을 여럿 담은 주문이 섞여 있다. */
export type Manager = string | null | { name?: Text; names?: string[] | null };

interface Day {
  date?: Text;
  time?: Text;
}

export interface DrawingEvent {
  action?: Text;
  by_user_name?: Text;
  transferred_at?: Text;
  at?: Text;
  review_check?: { checked?: boolean } | null;
}

/** 금액은 숫자, 글, `{ amount, raw }` 세 가지로 저장돼 있다. */
export interface Money {
  amount?: unknown;
  raw?: unknown;
}

interface Payment {
  deposit?: unknown;
  discount?: unknown;
}

export interface OrderData {
  parties?: { customer?: { name?: Text; phone?: Text } | null; orderer?: { name?: Text } | null; manager?: Manager } | null;
  site?: { address_full?: Text; address_main?: Text; address_detail?: Text } | null;
  notes?: { address_note?: Text; phone_note?: Text; measurement_note?: Text } | null;
  schedule?: { measurement?: Day | null; construction?: Day | null } | null;
  workflow?: { stage?: Text } | null;
  items?: OrderItem[] | null;
  totals?: Record<string, unknown> | null;
  payment?: (Payment & { free_input?: unknown }) | null;
  payments?: (Payment & { free_input?: { value?: unknown; raw?: unknown } | null }) | null;
  assignments?: { drawing_assignee_user_ids?: unknown } | null;
  drawing_status?: Text;
  drawing_assignees?: { name?: Text }[] | null;
  drawing_transfer_history?: (DrawingEvent | null)[] | null;
  drawing_current_files?: DrawingFile[] | null;
}

export type AttachmentAnswer = { success?: boolean; attachments?: ItemAttachment[] };

export interface DetailPayload {
  success?: boolean;
  structured_data?: OrderData | null;
  role_assignees?: Record<string, string> | null;
  /** 이 칸이 아예 없으면 첨부를 따로 받아야 한다. */
  attachments?: ItemAttachment[] | AttachmentAnswer | null;
}
