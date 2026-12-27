/** 도면 한 장의 생산 기록을 받고 저장하고 지운다. */
import { attr } from '../lib/dom';
import { OFFLINE, type Written } from '../lib/write';
import type { Ink, InkObject } from './types';

const NOTES = '/api/production/drawing-notes';
/** 서버가 받는 기록의 한도. */
const MAX_LETTERS = 8000000;
/** 기록을 도면에 합치는 동안 서버가 답을 늦게 줄 수 있다. */
const SAVE_MS = 30000;

export const TOO_LARGE = '기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.';
const FAILED = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';

/** 서버가 까닭을 글로 주지 않았을 때 대신 보일 글. */
const REFUSE: Record<string, string> = {
  PEN_FORBIDDEN: '펜 기록은 정해진 사람만 쓸 수 있어요.',
  NOTE_CHANGED: '다른 곳에서 먼저 저장했어요. 닫고 다시 열어 주세요.',
  DRAWING_NOT_CURRENT: '도면이 바뀌었어요. [다시 받기]를 눌러 주세요.',
  NOT_AN_IMAGE: '그림 도면에만 적을 수 있어요.',
  NOTE_TOO_LARGE: TOO_LARGE,
  BAD_REQUEST: '보낸 값이 올바르지 않아요.',
};

/** 저장된 기록. */
export interface Note {
  id?: number;
  version?: number;
  by?: string;
  at?: string;
  view_url?: string;
  objects?: InkObject[];
  base_w?: number;
  base_h?: number;
}

/** 앞에서 막힌 요청은 `data` 가 null 이거나 `error` 가 글이 아닐 수 있다. */
interface Answer {
  success?: boolean;
  data?: { note?: Note | null; code?: string } | null;
  code?: string;
  error?: unknown;
  message?: unknown;
}

export type Sent = Partial<Written<Answer>>;

/** 받지 못하면 null 이다. 기록이 아직 없으면 `note` 가 null 이다. */
export async function loadNote(card: Element): Promise<{ note: Note | null } | null> {
  const url = `${NOTES}?order_id=${encodeURIComponent(attr(card, 'data-order-id'))}&drawing_key=${encodeURIComponent(attr(card, 'data-key'))}`;
  try {
    const response = await fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
    const body = response.ok ? await response.json() as Answer | null : null;
    return body?.success === true && body.data ? { note: body.data.note ?? null } : null;
  } catch {
    return null;
  }
}

interface SaveOptions extends RequestInit {
  headers?: Record<string, string>;
  timeoutMs?: number;
}

type Page = Window & {
  fomsMutationFetch?: (url: string, options: SaveOptions) => Promise<Sent>;
  fomsCsrfToken?: () => string;
};

export function csrfHeader(): Record<string, string> {
  const { fomsCsrfToken } = window as Page;
  return fomsCsrfToken ? { 'X-CSRFToken': fomsCsrfToken() } : {};
}

/** 공용 저장 함수가 실리지 않은 화면에서 쓴다. */
async function sendDirectly(url: string, options: SaveOptions): Promise<Sent> {
  const response = await fetch(url, options);
  const body = await response.json().catch(() => null) as Answer | null;
  return { ok: response.ok, status: response.status, data: body ?? {} };
}

async function send(options: SaveOptions): Promise<Sent> {
  const headers = { ...options.headers, ...csrfHeader() };
  try {
    return await ((window as Page).fomsMutationFetch ?? sendDirectly)(NOTES, { ...options, headers });
  } catch {
    return { ok: false, kind: 'network', status: 0 };
  }
}

export interface Draft {
  card: Element;
  /** 처음 받은 기록의 번호. 그사이 다른 곳에서 저장했으면 서버가 거절한다. */
  version: number;
  objects: InkObject[];
}

export const isTooLarge = (objects: InkObject[]): boolean => JSON.stringify(objects).length > MAX_LETTERS;

const idsOf = ({ card }: Draft): object => ({ order_id: Number(attr(card, 'data-order-id')), drawing_key: attr(card, 'data-key') });

function eraseNote(draft: Draft): Promise<Sent> {
  const body = JSON.stringify({ ...idsOf(draft), seen_version: draft.version });
  return send({ method: 'DELETE', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body });
}

/** 기록은 폼 칸의 한도보다 클 수 있어 파일로 보낸다. */
async function putNote(draft: Draft, ink: Ink): Promise<Sent> {
  const { w, h } = ink.base();
  const payload = JSON.stringify({ ...idsOf(draft), objects: draft.objects, base_w: w, base_h: h, seen_version: draft.version });
  const picture = await ink.toPng();
  if (!picture) return { status: 500 };
  const form = new FormData();
  form.append('payload', new Blob([payload], { type: 'application/json' }), 'payload.json');
  form.append('ink', picture, 'ink.png');
  return send({ method: 'PUT', credentials: 'same-origin', body: form, timeoutMs: SAVE_MS });
}

/** 다 지웠으면 저장된 기록을 없앤다. */
export async function saveNote(draft: Draft, ink: Ink): Promise<Sent> {
  try {
    return await (draft.objects.length ? putNote(draft, ink) : eraseNote(draft));
  } catch {
    return { status: 500 };
  }
}

const isCut = ({ status, kind }: Sent): boolean => status === 0 || kind === 'network' || kind === 'timeout';

export function whyFailed(sent: Sent): string {
  if (isCut(sent)) return OFFLINE;
  const { error, message, data, code } = sent.data ?? {};
  const written = [error, message].find((text): text is string => typeof text === 'string' && text !== '');
  return written ?? REFUSE[data?.code || code || ''] ?? FAILED;
}
