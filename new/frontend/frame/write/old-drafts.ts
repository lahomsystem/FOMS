/** 옛 화면이 사람 표시 없이 넣어 둔 초안 묶기. */

import { device } from './device';
import type { SavedWrite } from './device-types';

const DAY_MS = 24 * 60 * 60 * 1000;
const DRAFT_API = '/api/erp/order-draft';

/** 보낼 차례가 된 저장. `older` 는 이 하나로 묶은 앞 초안들의 번호다. */
export interface QueuedWrite extends SavedWrite {
  older?: number[];
}

interface DraftBody {
  draft_key?: string;
  payload?: { data?: { customer_name?: unknown } };
}

export function bodyOf(saved: SavedWrite): DraftBody {
  try {
    return JSON.parse(saved.body as string) || {};
  } catch {
    return {};
  }
}

/** 하루가 지났는지. 넣은 시각을 모르는 것도 지난 것으로 친다. */
export function isExpired(saved: SavedWrite): boolean {
  return !(Date.now() - saved.createdAt < DAY_MS);
}

function oldDraftKey(saved: SavedWrite): string | undefined {
  if (saved.subject || saved.state || isExpired(saved) || saved.url !== DRAFT_API) return undefined;
  const key = bodyOf(saved).draft_key;
  return key && device.plainHeaders(saved.headers)['x-if-match'] ? key : undefined;
}

/**
 * 옛 화면은 초안을 저장할 때마다 하나씩 쌓았다. 초안마다 마지막 것 하나로 묶는다.
 * 서버가 앞의 것을 이미 받았을 수 있어 앞 본문부터 보낸다. 남의 초안이면 서버가 받지 않는다.
 */
export function joinOldDrafts(saves: SavedWrite[]): QueuedWrite[] {
  const last = new Map<string, QueuedWrite>();
  const joined = new Set<QueuedWrite>();
  const queued = saves.map((saved): QueuedWrite => {
    const draftKey = oldDraftKey(saved);
    if (!draftKey) return saved;
    const before = last.get(String(draftKey));
    if (before) joined.add(before);
    const draft: QueuedWrite = {
      ...saved,
      key: `order-draft:${draftKey}`,
      older: before ? [...before.older ?? [], before.id] : [],
      earlier: before ? [...before.earlier ?? [], before.body as string] : [],
    };
    last.set(String(draftKey), draft);
    return draft;
  });
  return queued.filter((saved) => !joined.has(saved));
}
