/**
 * 펜으로 저장한 장을 다시 열어 고칠 때 쓰는 기록.
 *
 * 처음 원본 그림을 바탕에 깔고 전에 쓴 것을 다시 얹는다. 기록은 그 장을 열 때 한 번만 받아 들고 있는다.
 */
import type { Envelope } from '../../shell/api';
import type { Ink, Note, Stroke } from './final-pen-engines';

export interface Sheet {
  n: number;
  key: string;
  url: string;
  is_image: boolean;
  saved: boolean;
  /** 전에 펜으로 저장한 장. */
  pen?: boolean;
  /** 펜으로 쓰기 전의 원본 그림. */
  base_url?: string;
  note?: Note;
}

/** 저장할 때 그림과 함께 보내는 값. */
export interface SheetNote {
  key: string;
  /** 이 장을 열었을 때의 key. 그사이 도면이 바뀌었는지 서버가 견준다. */
  seen_key: string;
  objects: Stroke[];
  base_w: number;
  base_h: number;
}

/** 펜 주소에서 받는다. 연결이 끊겼거나 JSON 이 아니거나 거절당했으면 null 이다. */
async function read<T>(url: string): Promise<T | null> {
  try {
    const response = await fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
    const body = await response.json() as Envelope<T> | null;
    return body?.success === true ? body.data ?? null : null;
  } catch {
    return null;
  }
}

export const penUrl = (orderId: string): string => `/api/orders/${encodeURIComponent(orderId)}/final-pen`;

/** 도면 목록과, 고쳐도 공장에 보내지 못하는 까닭. */
export interface SheetList {
  sheets: Sheet[];
  blocked?: string;
}

/** 도면 목록. 받지 못했으면 null 이다. */
export async function readSheets(orderId: string): Promise<SheetList | null> {
  const data = await read<Partial<SheetList>>(penUrl(orderId));
  return Array.isArray(data?.sheets) ? { sheets: data.sheets, blocked: data.blocked } : null;
}

/** 펜 화면에 띄울 장. 고칠 도면을 가리킨 단추면 그 장만 새로 저장할 장으로 띄운다. */
export function sheetsFor(opener: HTMLElement, sheets: Sheet[]): Sheet[] {
  const { penKey } = opener.dataset;
  return penKey ? sheets.filter(({ key }) => key === penKey).map((sheet) => ({ ...sheet, saved: false })) : sheets;
}

/** 전에 쓴 기록. 받지 못했으면 null 이고, 그 장은 쓰지 못하게 둔다. 빈 기록으로 저장하면 전에 쓴 것이 사라진다. */
export async function readNote(orderId: string, sheet: Sheet): Promise<Note | null> {
  if (!sheet.pen) return { objects: [] };
  if (sheet.note) return sheet.note;
  const data = await read<{ note?: Note }>(`${penUrl(orderId)}?key=${encodeURIComponent(sheet.key)}`);
  const note = data?.note;
  if (!note || !Array.isArray(note.objects)) return null;
  sheet.note = note;
  return note;
}

export function noteToSend(sheet: Sheet, seenKey: string, ink: Ink): SheetNote {
  const base = ink.base();
  return { key: sheet.key, seen_key: seenKey, objects: ink.objects(), base_w: base.w, base_h: base.h };
}

/** 저장한 뒤의 장. 바탕은 처음 원본 그대로 두고, 기록은 방금 보낸 것으로 바꾼다. */
export function markSaved(sheet: Sheet, { objects, base_w, base_h }: SheetNote, currentKey?: string): void {
  sheet.saved = true;
  sheet.base_url ||= sheet.url;
  sheet.pen = true;
  sheet.note = { objects, base_w, base_h };
  if (!currentKey) return;
  sheet.key = currentKey;
  sheet.url = `/api/files/view/${currentKey}`;
}
