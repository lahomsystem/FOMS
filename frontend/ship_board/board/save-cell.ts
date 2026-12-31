/** 고친 칸을 저장한다. 같은 칸을 잇달아 고치면 앞의 저장이 끝난 뒤 마지막 값만 보낸다. */
import type { SavedVersion } from '../lib/save-line';
import { raiseVersion, saveInLine } from '../lib/save-line';

export type CellValue = string | string[] | { text: string; color: string }[];

export type SaveCell = (orderId: string, field: string, value: CellValue) => void;

interface Reply {
  success?: boolean;
  message?: string;
  data?: SavedVersion | null;
}

const isWorkers = (field: string): boolean => field === 'construction_workers';

async function send(orderId: string, field: string, value: CellValue): Promise<void> {
  const reply = await fetch(`/api/erp/shipment/update/${orderId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: JSON.stringify({ [field]: value }),
  });
  const data = await reply.json().catch(() => null) as Reply | null;
  if (!reply.ok || !data?.success) throw new Error(data?.message || `HTTP ${reply.status}`);
  raiseVersion(orderId, data.data ?? {}, isWorkers(field));
}

/** 칸마다 줄을 세우는 저장 함수를 만든다. 실패한 저장은 다시 보내지 않고, 그사이 새로 고친 값은 보낸다. */
export function makeSaver(): SaveCell {
  /** 보내는 중인 칸과 그다음에 보낼 값. */
  const sending = new Map<string, { next: CellValue | null }>();

  return async function save(orderId, field, value): Promise<void> {
    const cell = `${orderId}::${field}`;
    const waiting = sending.get(cell);
    if (waiting) {
      waiting.next = value;
      return;
    }
    const line = { next: value as CellValue | null };
    sending.set(cell, line);
    while (line.next !== null) {
      const now = line.next;
      line.next = null;
      try {
        await saveInLine(orderId, () => send(orderId, field, now), isWorkers(field));
      } catch (error) {
        console.error('출고 표의 칸을 저장하지 못했습니다.', { orderId, field, error });
      }
    }
    sending.delete(cell);
  };
}
