/** 주문 상세에 쓸 자료를 읽고, 화면에 적을 글로 바꾼다. */
import type { Attachment } from './shared-parts';

/** 화면을 연 동안 기억하는 것. 열쇠는 주문 번호다. */
export interface Store {
  payloads: Record<string, Payload>;
  attachments: Record<string, Attachment[]>;
  /** 상세를 몇 번째로 읽는지. 앞서 보낸 요청의 답이 늦게 오면 이 번호로 가려 버린다. */
  turns: Record<string, number>;
}

export interface Item {
  product_name?: string;
  name?: string;
  spec?: string;
  spec_width?: string | number;
  spec_depth?: string | number;
  spec_height?: string | number;
  internal?: string;
  color?: string;
  option_detail?: string;
  options?: string;
  handle?: string;
  misc?: string;
  extra_input?: string;
  price?: number;
}

interface Person { name?: string; names?: string[]; phone?: string }
interface Visit { date?: string; time?: string }

export interface OrderData {
  parties?: { customer?: Person; orderer?: Person; manager?: Person | string };
  site?: { address_full?: string; address_main?: string; address_detail?: string };
  notes?: { address_note?: string; phone_note?: string; measurement_note?: string };
  schedule?: { measurement?: Visit; construction?: Visit };
  items?: Item[];
}

export interface Payload {
  success?: boolean;
  structured_data?: OrderData;
  /** 이 칸이 없으면 첨부는 따로 읽는다. */
  attachments?: Attachment[] | object | null;
}

export const newStore = (): Store => ({ payloads: {}, attachments: {}, turns: {} });

/** 거절이나 JSON 이 아닌 답이면 `fallback` 을 돌려준다. 연결이 끊기면 던진다. */
export async function readJson<T>(url: string, fallback: T): Promise<T> {
  const response = await fetch(url);
  const type = response.headers.get('content-type') ?? '';
  if (!response.ok) console.warn('주문 상세를 받지 못했습니다:', url, response.status);
  if (!response.ok || !type.includes('application/json')) return fallback;
  try {
    return await response.json() as T;
  } catch (error) {
    console.error('주문 상세의 답을 읽지 못했습니다:', url, error);
    return fallback;
  }
}

/** 주문마다 한 번만 읽는다. 실패한 답은 기억하지 않아 다시 펼치면 또 읽는다. */
export async function readPayload(store: Store, orderId: number): Promise<Payload | null> {
  const kept = store.payloads[orderId];
  if (kept) return kept;
  const payload = await readJson<Payload | null>(`/api/orders/${orderId}/detail-payload`, null);
  if (payload?.success) store.payloads[orderId] = payload;
  return payload;
}

/** 화면에 적을 글. 백틱과 $ 앞에는 예전부터 역슬래시가 붙어 나온다. */
export function plain(value: unknown): string {
  return value ? String(value).replace(/[`$]/g, '\\$&') : '';
}

export function orDash(value: unknown): string {
  return value === null || value === undefined ? '-' : String(value).trim() || '-';
}

export function visitText(visit: Visit | undefined): string {
  const date = String(visit?.date || '').trim();
  const time = String(visit?.time || '').trim();
  if (!date || date === '-') return '-';
  return time ? `${date} ${time}` : date;
}

export function addressText({ address_full: full, address_main: main, address_detail: detail }: NonNullable<OrderData['site']>): string {
  if (full) return full;
  return (main && detail ? `${main} ${detail}`.trim() : main) || detail || '-';
}

/** 담당자가 여럿이면 대표를 맨 앞에 적는다. 이름 칸에 쉼표나 빗금으로 이어 적은 것도 나눈다. */
export function managerText(manager: Person | string | undefined): string {
  const { name, names } = manager && typeof manager === 'object' ? manager : { name: manager, names: undefined };
  const written = String(name || '').split(/[,/\n]/).map((part) => part.trim()).filter(Boolean);
  const first = written[0] ?? '';
  const listed = written.length === 1 && Array.isArray(names) && names.includes(first);
  const all = listed ? [first, ...names.filter((each) => each !== first)] : written;
  return all.join(', ') || '-';
}

/** 가로 · 깊이 · 높이. 칸이 모두 비었으면 '100x60x200' 처럼 한 줄로 적은 규격을 나눈다. */
export function specText(item: Item): string {
  let sizes: (string | number | undefined)[] = [item.spec_width, item.spec_depth, item.spec_height];
  if (!sizes.some(Boolean) && item.spec) sizes = String(item.spec).trim().split(/[xX*×]/).map((part) => part.trim());
  const [width, depth, height] = sizes;
  const parts = [['W', width], ['D', depth], ['H', height]].filter(([, size]) => size && size !== '-');
  return parts.map(([side, size]) => `${side}:${size}`).join(' × ') || '-';
}

export function priceText({ price }: Item): string {
  return price ? `${price.toLocaleString('ko-KR')}원` : '-';
}
