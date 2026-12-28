/** 펜으로 쓴 그림과 기록을 서버에 보낸다. */
import { send } from '../../shell/send';
import type { FactoryNote, Warning } from './final-pen-fix';
import { penUrl, type SheetNote } from './final-pen-note';
import type { Refusal } from './final-pen-words';

export interface SavedData {
  code?: string;
  current_key?: string;
  handover?: { ready?: boolean } | null;
  /** 보내기 전에 되물을 것. */
  warnings?: Warning[];
}

interface SaveAnswer extends Refusal {
  success?: boolean;
  data?: SavedData | null;
}

export interface SaveResult {
  ok: boolean;
  status: number;
  data: SaveAnswer;
}

const TIMEOUT_MS = 30000;

/** 쓴 그림과 기록을 함께 보낸다. 기록은 글 칸의 크기 한도에 걸리지 않게 파일로 싣는다. */
export async function sendPicture(orderId: string, picture: Blob | null, note: SheetNote & Partial<FactoryNote>): Promise<SaveResult> {
  if (!picture) return { ok: false, status: 500, data: {} };
  const form = new FormData();
  form.append('payload', new Blob([JSON.stringify(note)], { type: 'application/json' }), 'payload.json');
  form.append('ink', picture, 'ink.png');
  return send<SaveAnswer>(penUrl(orderId), { method: 'PUT', credentials: 'same-origin', body: form, timeoutMs: TIMEOUT_MS });
}
