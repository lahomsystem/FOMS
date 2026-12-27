/** 새 주문 마법사가 함께 쓰는 형. */

/** 값을 적거나 고르는 칸. */
export type Field = HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;

/** 초안을 저장해 달라고 알리는 함수. */
export type SaveDraft = () => void;

export interface DraftAttachment {
  tmp_key: string;
  filename: string;
}

export interface SpecRow {
  spec_width: string;
  spec_depth: string;
  spec_height: string;
}

export interface DraftItem {
  product_name: string;
  spec_rows: SpecRow[];
  internal: string;
  color: string;
  option_detail: string;
  handle: string;
  misc: string;
  price: string;
  measurement_date: string;
  construction_date: string;
  extra_input: string;
  attachments: DraftAttachment[];
}

export interface DraftVisits {
  measurement_date: string;
  measurement_time: string;
  construction_date: string;
  construction_time: string;
}

export interface DraftSchedule extends DraftVisits {
  sales_manager: string;
  construction_manager: string;
  load_date: string;
  notes: string;
}

export interface DraftFlags {
  regional_order: boolean;
  regional_construction_type: string;
  factory2: boolean;
  urgent: boolean;
  urgent_reason: string;
}

export interface DraftBasic {
  customer_name: string;
  phone: string;
  orderer: string;
  address: string;
  received_date: string;
}

/** 저장해 둔 초안은 칸이 빠져 있을 수 있다. */
export type SavedItem = Partial<Omit<DraftItem, 'spec_rows' | 'attachments'>> & {
  spec_rows?: Partial<SpecRow>[] | null;
  attachments?: (Partial<DraftAttachment> | null)[] | null;
};

export type SavedData = Partial<DraftBasic> & {
  deposit?: string | null;
  items?: SavedItem[] | null;
  schedule?: Partial<DraftSchedule> | null;
  flags?: Partial<DraftFlags> | null;
};

export interface SavedPayload {
  schema_version?: number;
  step?: number;
  data?: SavedData | null;
}

export interface DraftData extends DraftBasic {
  items: DraftItem[];
  schedule: DraftSchedule;
  flags: DraftFlags;
  deposit: string;
}

export interface DraftPayload {
  schema_version: number;
  step: number;
  data: DraftData;
}

/** 두 초안을 합친 것. 주문 구분과 담당자는 합치지 않는다. */
export interface MergedPayload {
  schema_version: number;
  step: number;
  data: DraftBasic & { deposit: string; items: DraftItem[]; schedule: DraftVisits };
}

export interface WizardTotals {
  items_total: number;
  deposit_amount: number;
  balance_amount: number;
}

/** 첨부 스크립트가 내놓은 것 가운데 여기서 쓰는 것. */
export interface AttachmentReader {
  readAttachments: (card: Element) => DraftAttachment[];
}
