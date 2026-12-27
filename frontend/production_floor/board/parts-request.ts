/** 도면 카드의 저장 요청을 만들어 보낸다. */

import { reasonText } from '../../shell/api';
import { attr } from '../lib/dom';
import type { Pending } from '../lib/links';
import { type Card, others } from './parts-others';

export const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';

type Body = Record<string, unknown>;

interface Request {
  url: string;
  body: Body;
}

/** 저장한 답. `data` 는 서버가 보낸 글 전체다. */
export interface Reply<T> {
  ok?: boolean;
  kind?: string;
  status?: number;
  message?: string;
  data?: Partial<T>;
}

type Sender = <T>(url: string, options: RequestInit) => Promise<Reply<T> | null>;

async function sendDirectly<T>(url: string, options: RequestInit): Promise<Reply<T>> {
  const response = await fetch(url, options);
  const data = await response.json() as (T & { error?: string; message?: string }) | null;
  return { ok: response.ok, status: response.status, data: data ?? {}, message: reasonText(data?.error) || data?.message || '' };
}

export async function post<T>({ url, body }: Request): Promise<Reply<T>> {
  const options: RequestInit = {
    method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  };
  const { fomsMutationFetch } = window as Window & { fomsMutationFetch?: Sender };
  try {
    return await (fomsMutationFetch ?? sendDirectly)<T>(url, options) ?? {};
  } catch {
    return { ok: false, kind: 'network', status: 0, data: {}, message: OFFLINE };
  }
}

const sheetOf = (card: Card): Body => ({ order_id: Number(attr(card, 'data-order-id')), drawing_key: attr(card, 'data-key') });

/** 창에서 본 모습을 함께 보낸다. 그사이 바뀌었으면 서버가 거절한다. */
function markBody(job: Pending, card: Card): Body {
  const { cfg, crew, modal } = others;
  // 시작 창에서 다른 사람을 골랐으면 그 사람에게 맡기는 일이다.
  const forOther = job.action === 'take' && job.to != null && String(job.to) !== String(cfg.me_id);
  const action = forOther ? 'takeover' : job.action;
  const seen = attr(card, 'data-state');
  const holder = attr(card, 'data-picked-id');
  const body: Body = { ...sheetOf(card), part: attr(card, 'data-part') || cfg.part, action, seen, seen_me: crew?.of(card).me || 'none' };
  if (seen === 'need' || forOther) body.seen_by = holder ? Number(holder) : null;
  if (job.target != null) body.target_user_id = job.target;
  if (job.to != null && action === 'takeover') body.to_user_id = job.to;
  modal.seenCancel?.(job, body);
  return body;
}

export function requestFor(job: Pending): Request {
  const { cfg } = others;
  if (job.action === 'bulk') {
    return { url: '/api/production/part-marks/basic', body: { part: cfg.part, seen: 'none', items: job.cards.map(sheetOf) } };
  }
  const card = job.cards[0] as Card;
  const order = `/api/orders/${encodeURIComponent(attr(card, 'data-order-id'))}`;
  if (job.action === 'complete') return { url: `${order}/production/complete`, body: {} };
  if (job.action === 'factory') return { url: `${order}/production/factory-done`, body: { factory: job.factory, done: true } };
  return { url: '/api/production/part-marks', body: markBody(job, card) };
}
