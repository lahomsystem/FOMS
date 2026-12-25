/** 자재 목록 관리 화면의 서버 부르기 · 알림 · 글 만들기. */
import { byId } from '../lib/dom';

const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const REFUSED = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
const CATEGORY_LABEL: Record<string, string> = { BOARD: '판재', EDGE: '엣지', GLASS: '유리·거울', HARDWARE: '철물', ETC: '기타' };
const CATEGORY_COLOR: Record<string, string> = { BOARD: 'k-mdf18', EDGE: 'k-add', GLASS: 'k-pb15', HARDWARE: 'k-mdf27', ETC: 'k-etc' };

export interface Answer<T> {
  ok: boolean;
  code: string;
  data: Partial<T>;
  message: string;
}

interface Reply {
  success?: unknown;
  data?: unknown;
  error?: unknown;
}

export const label = (code: string): string => CATEGORY_LABEL[code] || code;
export const color = (code: string): string => CATEGORY_COLOR[code] || 'k-etc';

/** 서버 시각(시간대 표시가 없으면 UTC)을 한국 날짜 "MM/DD" 로 바꾼다. */
export function mdText(iso: string | null): string {
  if (!iso) return '';
  const t = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z');
  if (isNaN(t)) return '';
  const d = new Date(t + 9 * 3600 * 1000);
  return ('0' + (d.getUTCMonth() + 1)).slice(-2) + '/' + ('0' + d.getUTCDate()).slice(-2);
}

function requestOf(method: string, body: unknown): RequestInit {
  const headers: Record<string, string> = { Accept: 'application/json' };
  const request: RequestInit = { method, credentials: 'same-origin', headers };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    request.body = JSON.stringify(body);
  }
  const token = (window as Window & { fomsCsrfToken?: () => string }).fomsCsrfToken;
  if (method !== 'GET' && typeof token === 'function') headers['X-CSRFToken'] = token();
  return request;
}

function readReply<T>(accepted: boolean, json: Reply | null): Answer<T> {
  const info = (json?.data && typeof json.data === 'object' ? json.data : {}) as Partial<T> & { code?: string };
  if (json && accepted && json.success === true) return { ok: true, code: '', data: info, message: '' };
  const reason = typeof json?.error === 'string' ? json.error : '';
  return { ok: false, code: String(info.code || ''), data: {}, message: reason || REFUSED };
}

/** 연결이 끊겨도 던지지 않고 거절과 같은 꼴로 답한다. */
export async function call<T>(method: string, url: string, body?: unknown): Promise<Answer<T>> {
  const request = requestOf(method, body);
  try {
    const res = await window.fetch(url, request);
    const json = (await res.json().catch(() => null)) as Reply | null;
    return readReply<T>(res.ok, json);
  } catch {
    return { ok: false, code: '', data: {}, message: OFFLINE };
  }
}

let toastTimer = 0;

export function toast(text: string): void {
  const box = byId('fpmToast');
  if (!box) return;
  box.textContent = text;
  box.classList.add('is-on');
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => box.classList.remove('is-on'), 2600);
}
