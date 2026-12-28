/** 서버가 주는 명세서 한 장의 꼴. */

export type Line = {
  ref: string; name: string; spec?: string; qty: number | string; unit?: string; source: string;
  unit_price: number | null; orig_unit_price?: number | null; amount: number | null; reason?: string; note?: string; basis?: string;
  width?: number | string | null; width_minus?: number | null; width_reason?: string;
};
export type Group = { ref: string; title: string; subtotal: number; item_uid?: string; lines: Line[] };
export type Drawing = { no: number; name: string; url: string; thumb_url?: string; is_image: boolean; uids?: string[] };
export type Question = { id: number; line: string; text: string; asked_by: string; asked_at: string; answer?: string };
export type WidthPreset = { name: string; minus: number; product?: string };

export type Statement = {
  id: number; version: number; status: string; status_text: string; doc_no?: string; date?: string; order_id: number;
  revision_of?: number | null; reason?: string; issued_at?: string; issued_by?: string; partner_ack_at?: string; partner_org_id?: number;
  needs: string[]; groups: Group[]; drawings?: Drawing[]; questions?: Question[]; width_presets?: WidthPreset[]; lost_edits?: string[];
  total: number; supply: number; vat: number; prev_balance?: number | null; after_balance?: number | null;
};

/** 커스텀 줄은 금액을, 자동 줄은 단가와 이유를 고친다. */
export type Edit = { ref: string; amount?: string; unit_price?: number | string | null; reason?: string };
