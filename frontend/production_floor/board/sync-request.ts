/** 화면에 있는 주문들의 도면 표시를 서버에서 받는다. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import type { FinishOffer, Mark } from '../lib/links';

type Card = HTMLElement;

/** 도면 표시 한 줄. `word` 와 `tone` 은 다른 파트의 카드에 적을 글과 색이다. */
export interface SyncMark extends Mark {
  part?: string;
  word?: string;
  tone?: string;
}

interface Block {
  kind?: string;
  text?: string;
  why?: string;
  code?: string;
}

/** 주문 하나가 지금 막혔는지. 막힌 도면만 있으면 `keys`, 주문이 통째로 막혔으면 `all` 이다. */
export interface OrderBlock {
  keys?: Record<string, Block>;
  all?: Block | null;
  /** 이 주문의 지금 도면 목록. */
  dkeys?: unknown;
  /** 보류 표와 까닭. 보류하지 않았으면 빈 글이고, 주문 보류를 쓰지 않으면 없다. */
  hold?: string;
}

export interface Synced {
  marks: SyncMark[];
  blocks: Record<string, OrderBlock | null>;
  /** 제작 완료할 수 있게 됐거나 없게 된 주문. */
  finish: Record<string, FinishOffer | null>;
  server_time: string;
}

type Answer = Pick<Synced, 'marks' | 'server_time'> & Partial<Synced>;

const SYNC_URL = '/api/production/part-marks';
/** 서버가 한 번에 받아 주는 주문 수. */
const MAX_IDS = 300;

/** 남의 공장 카드와 다른 탭으로 옮긴 카드까지 모두. */
export const allCards = (): Card[] => Array.from(root.querySelectorAll<Card>('[data-pp-card], [data-pp-away], [data-pp-elsewhere]'));

/** 카드가 빠져 있어도 함께 지켜보는 주문들. */
export const watchedOrders = (): string[] => Array.from(root.querySelectorAll('[data-pp-orders]')).flatMap((node) => attr(node, 'data-pp-orders').split(' '));

export function orderIds(): string[] {
  const ids = [...allCards().map((card) => attr(card, 'data-order-id')), ...watchedOrders()];
  return Array.from(new Set(ids.filter(Boolean)));
}

function chunks(ids: string[]): string[][] {
  const parts: string[][] = [];
  for (let start = 0; start < ids.length; start += MAX_IDS) parts.push(ids.slice(start, start + MAX_IDS));
  return parts;
}

/** 못 받았거나 답이 이상하면 null 이다. */
async function fetchChunk(ids: string[], since: string): Promise<Answer | null> {
  const url = `${SYNC_URL}?order_ids=${ids.join(',')}&since=${encodeURIComponent(since)}`;
  try {
    const response = await fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
    if (!response.ok) return null;
    const body = await response.json() as { success?: boolean; data?: Answer } | null;
    const data = body?.success === true ? body.data : null;
    return data && Array.isArray(data.marks) && typeof data.server_time === 'string' ? data : null;
  } catch {
    return null;
  }
}

/** `since` 뒤에 바뀐 것을 받는다. 나눠 받다가 하나라도 못 받으면 모두 버리고 null 이다. */
export async function fetchSynced(ids: string[], since: string): Promise<Synced | null> {
  const answers = await Promise.all(chunks(ids).map((part) => fetchChunk(part, since)));
  const all: Synced = { marks: [], blocks: {}, finish: {}, server_time: '' };
  for (const answer of answers) {
    if (!answer) return null;
    all.marks.push(...answer.marks);
    Object.assign(all.blocks, answer.blocks);
    Object.assign(all.finish, answer.finish);
    // 다음에는 가장 이른 서버 시각부터 받아야 빠지는 표시가 없다.
    if (!all.server_time || answer.server_time < all.server_time) all.server_time = answer.server_time;
  }
  return all;
}
