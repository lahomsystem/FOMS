/** 주문 화면이 창에 내놓은 이름들. 주문 구역의 것이라 온 저장소에 선언하지 않고, 알림톡이 쓰는 모양만 적는다. */
import type { SentRecord } from './trace_chip';

/** 주문 화면이 열릴 때 받아 둔 주문 내용. 여기 적은 것만 본다. */
interface OrderData {
  alimtalk_measurement?: SentRecord | null;
  alimtalk_share?: SentRecord | null;
  [key: string]: unknown;
}

interface OrderPage {
  ORDER_ID?: number | string | null;
  __erpLastStructuredData?: OrderData | null;
  fomsErpAutosave?: { isDirty?: () => boolean };
  erpIsDraftBackedOrder?: () => boolean;
  erpSaveStructured?: (options: { redirect: boolean }) => Promise<{ success?: boolean } | null | undefined>;
  erpToastVisibleHere?: () => boolean;
}

export const orderPage = window as unknown as OrderPage;
