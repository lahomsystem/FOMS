/** 저장을 보내고 답을 가른다. */

import { reasonText } from '../../shell/api';
import { page } from './device-types';

export const MUTATION_TIMEOUT_MS = 15000;

export interface WriteOptions extends RequestInit {
  /** 끊겼으면 기기에 넣는다. 나중에 저절로 다시 보내도 괜찮은 저장에만 켠다. */
  queue?: boolean;
  timeoutMs?: number;
}

interface Queued {
  queued: true;
}

interface ServerAnswer {
  success?: boolean;
  error?: unknown;
  message?: unknown;
}

export interface MutationResult {
  ok: boolean;
  kind: 'ok' | 'queued' | 'timeout' | 'network' | 'malformed' | '403' | '409' | '428' | 'error';
  /** 답이 없었으면 0 이다. */
  status: number;
  /** 서버가 보낸 답 전체. */
  data: object;
  /** 직원에게 보일 글. 성공했으면 비어 있다. */
  message: string;
}

const STATUS_MESSAGES: Readonly<Record<number, string>> = {
  403: '권한이 없습니다.',
  409: '다른 요청과 충돌했습니다. 새로고침 후 다시 시도하세요.',
  428: '최신 정보가 아닙니다. 새로고침 후 다시 시도하세요.',
};

/** 네트워크 실패일 때만 기기에 넣는다. 서버가 답했으면 거절이라도 그대로 준다. 기기에도 못 넣으면 처음 실패를 던진다. */
export async function writeFetch(url: string, options?: WriteOptions | null): Promise<Response | Queued> {
  const given = options ?? {};
  try {
    return await fetch(url, given);
  } catch (error) {
    if (given.queue !== true || !(error instanceof TypeError) || !page.fomsOfflineEnabled?.() || !page.fomsOfflineEnqueueRequest) throw error;
    await page.fomsOfflineEnqueueRequest(url, given as object).catch(() => { throw error; });
    window.dispatchEvent(new CustomEvent('foms:sync-changed', { detail: { source: 'enqueue' } }));
    return { queued: true };
  }
}

/** 까닭은 `error` 에 글이나 `{message}` 로 적히고, 옛 주소는 `message` 에 적는다. */
function serverMessage({ error, message }: ServerAnswer): string {
  const reason = typeof error === 'string' || typeof error === 'object' ? reasonText(error) : '';
  return reason || (typeof message === 'string' ? message : '');
}

async function sortAnswer(response: Response): Promise<MutationResult> {
  const { status } = response;
  const data = await response.json().catch(() => null) as ServerAnswer | null;
  if (data === null) return { ok: false, kind: 'malformed', status, data: {}, message: '서버 응답을 해석하지 못했습니다.' };
  if (response.ok && data.success !== false) return { ok: true, kind: 'ok', status, data, message: '' };
  const known = STATUS_MESSAGES[status];
  const kind = known ? String(status) as '403' | '409' | '428' : 'error';
  return { ok: false, kind, status, data, message: serverMessage(data) || known || `처리에 실패했습니다. (HTTP ${status})` };
}

/** 정한 시간 안에 답이 오기 시작해야 한다. 부르는 쪽이 그만두는 신호를 넘기면 시간은 재지 않는다. */
async function writeInTime(url: string, options: WriteOptions): Promise<Response | Queued> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs || page.FOMS_MUTATION_TIMEOUT_MS);
  try {
    return await writeFetch(url, { ...options, signal: options.signal || controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

/** 실패해도 던지지 않는다. 부르는 쪽은 `ok` 만 보면 된다. */
export async function mutationFetch(url: string, options?: WriteOptions | null): Promise<MutationResult> {
  try {
    const answer = await writeInTime(url, options ?? {});
    if ('queued' in answer) return { ok: true, kind: 'queued', status: 0, data: {}, message: '' };
    return await sortAnswer(answer);
  } catch (error) {
    if ((error as Error | null)?.name === 'AbortError') {
      return { ok: false, kind: 'timeout', status: 0, data: {}, message: '요청 시간이 초과되었습니다. 다시 시도하세요.' };
    }
    return { ok: false, kind: 'network', status: 0, data: {}, message: '네트워크 오류가 발생했습니다. 다시 시도하세요.' };
  }
}
