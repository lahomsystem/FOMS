/** AI 제안 칸이 서버에 묻고 받아 둔 값. */

export const API = '/api/erp-actions';
const CHUNK = 100;

export interface Proposal {
  id: string | number;
  label?: string;
  value_label?: string;
  agent_label?: string;
}

export interface Badge {
  on?: Record<string, boolean>;
  actions?: number;
  total?: number;
  labels?: string[];
}

interface Data extends Badge {
  items?: Record<string, Proposal | null>;
  message?: string;
  code?: string;
  reason?: string;
}

export interface Answer {
  ok: boolean;
  status: number;
  data: Data | null;
  error: string | null;
}

/** 서버에 묻는다. 연결이 끊기거나 답의 꼴이 틀려도 정해 둔 모양으로 돌려준다. */
export async function request(url: string, init?: RequestInit): Promise<Answer> {
  try {
    const response = await fetch(url, Object.assign({ credentials: 'same-origin', headers: { Accept: 'application/json' } }, init || {}));
    let body: { success?: boolean; data?: Data | null; error?: string } | null = null;
    try {
      body = await response.json();
    } catch {
      return { ok: false, status: response.status, data: null, error: '답을 읽지 못했어요.' };
    }
    if (!body || body.success !== true) {
      return { ok: false, status: response.status, data: (body && body.data) || null, error: (body && body.error) || '처리하지 못했어요.' };
    }
    return { ok: true, status: response.status, data: body.data as Data, error: null };
  } catch {
    return { ok: false, status: 0, data: null, error: '연결이 끊겼어요. 잠시 뒤 다시 해 주세요.' };
  }
}

export function postJson(url: string, payload: object): Promise<Answer> {
  return request(url, { method: 'POST', body: JSON.stringify(payload || {}),
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' } });
}

/** `badge` 는 한 번만 묻는다. `known` 은 주문 번호마다의 제안(없으면 null), `asking` 은 묻는 중인 번호다. */
export const kept: { badge: Badge | null; badgeAsk: Promise<Badge> | null; known: Record<string, Proposal | null> } = {
  badge: null,
  badgeAsk: null,
  known: {},
};

const asking: Record<string, boolean> = {};

export const isKnown = (id: string): boolean => Object.prototype.hasOwnProperty.call(kept.known, id);

export async function loadBadge(): Promise<Badge> {
  if (kept.badge) return kept.badge;
  if (!kept.badgeAsk) {
    kept.badgeAsk = request(`${API}/badge`).then((answer) => {
      kept.badge = answer.ok && answer.data ? answer.data : { on: {}, actions: 0, total: 0, labels: [] };
      return kept.badge;
    });
  }
  return kept.badgeAsk;
}

/** 모르는 주문 번호만 100개씩 묻는다. */
export async function loadProposals(orderIds: string[]): Promise<void> {
  const ids: string[] = [];
  orderIds.forEach((id) => {
    if (!isKnown(id) && !asking[id] && ids.indexOf(id) < 0) ids.push(id);
  });
  for (let i = 0; i < ids.length; i += CHUNK) {
    const part = ids.slice(i, i + CHUNK);
    part.forEach((id) => { asking[id] = true; });
    const answer = await request(`${API}/open?order_ids=${part.join(',')}`);
    const items = (answer.ok && answer.data && answer.data.items) || {};
    part.forEach((id) => { kept.known[id] = items[id] || null; delete asking[id]; });
  }
}
