/** 도면 카드의 저장 요청을 만들어 보낸다. */

import { reasonText } from '../../shell/api';
import { attr } from '../lib/dom';
import type { Pending } from '../lib/links';
import { type Card, others } from './parts-others';

export const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
export const SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
const WAIT_MS = 20_000;

type Body = Record<string, unknown>;

interface Request {
  url: string;
  body: Body;
  /** 두 번 처리되면 안 되는 저장이라 열쇠를 함께 보낸다. */
  once?: boolean;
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

/** 아직 답을 받지 못한 저장(주소와 본문)의 열쇠. 답만 끊겼을 수 있어, 다시 보낼 때 같은 열쇠를 써서 한 번만 처리되게 한다. */
const unanswered = new Map<string, string>();

function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `done-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function keyHeader(job: string): Record<string, string> {
  const key = unanswered.get(job) ?? newKey();
  unanswered.set(job, key);
  return { 'Idempotency-Key': key };
}

async function send<T>(url: string, options: RequestInit): Promise<Reply<T>> {
  const { fomsMutationFetch } = window as Window & { fomsMutationFetch?: Sender };
  try {
    return await (fomsMutationFetch ?? sendDirectly)<T>(url, options) ?? {};
  } catch {
    return { ok: false, kind: 'network', status: 0, data: {}, message: OFFLINE };
  }
}

/** 서버가 저장했는지 못 했는지 답했는지. 연결이 끊겼거나 서버 앞에서 막혔으면 false 다. */
export const answered = ({ data }: Reply<object>): boolean => Boolean(data && 'success' in data);

/** 답이 본문까지 20초 안에 오지 않으면 기다리기를 그만둔다. */
export async function post<T extends object>({ url, body, once }: Request): Promise<Reply<T>> {
  const text = JSON.stringify(body);
  const job = `${url} ${text}`;
  const stop = new AbortController();
  const headers = { 'Content-Type': 'application/json', ...(once ? keyHeader(job) : {}) };
  let clock = 0;
  const slow = new Promise<Reply<T>>((resolve) => {
    clock = window.setTimeout(() => {
      resolve({ ok: false, kind: 'timeout', status: 0 });
      stop.abort();
    }, WAIT_MS);
  });
  const reply = await Promise.race([send<T>(url, { method: 'POST', credentials: 'same-origin', headers, body: text, signal: stop.signal }), slow]);
  window.clearTimeout(clock);
  if (answered(reply)) unanswered.delete(job);
  return reply;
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
  if (job.action === 'complete') return { url: `${order}/production/complete`, body: {}, once: true };
  if (job.action === 'factory') return { url: `${order}/production/factory-done`, body: { factory: job.factory, done: true }, once: true };
  return { url: '/api/production/part-marks', body: markBody(job, card) };
}
