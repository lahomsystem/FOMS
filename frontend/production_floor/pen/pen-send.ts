/** 도면 한 장의 생산 기록을 받고 저장하고 지운다. */
import { attr } from '../lib/dom';
import { OFFLINE, type Written } from '../lib/write';
import type { Ink, InkObject } from './types';

const NOTES = '/api/production/drawing-notes';
/** 서버가 받는 기록의 한도. */
const MAX_LETTERS = 8000000;
/** 기록을 도면에 합치는 동안 서버가 답을 늦게 줄 수 있다. */
const SAVE_MS = 30000;
/** 그 밖의 답은 이만큼만 기다린다. */
export const WAIT_MS = 20000;

export const TOO_LARGE = '기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.';
export const NO_ANSWER = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
const FAILED = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
const UNREAD = '생산 기록을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.';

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
  /** `replaced` 는 쓰는 사이 도면이 바뀌어 이전 기록으로 저장했다는 뜻이다. */
  data?: { note?: Note | null; code?: string; replaced?: boolean } | null;
  code?: string;
  error?: unknown;
  message?: unknown;
}

export type Sent = Partial<Written<Answer>>;

const codeOf = ({ data, code }: Answer): string => data?.code || code || '';

/** 서버가 쓴 글이 먼저고, 없으면 까닭 번호의 글이다. */
function reasonOf(answer: Answer, otherwise: string): string {
  const written = [answer.error, answer.message].find((text): text is string => typeof text === 'string' && text !== '');
  return written ?? REFUSE[codeOf(answer)] ?? otherwise;
}

/** 쓰려는 도면이 그사이 새 도면으로 바뀌었다. */
export const isReplaced = ({ data }: Sent): boolean => codeOf(data ?? {}) === 'DRAWING_NOT_CURRENT';

/** 저장된 기록이나, 받지 못한 까닭. 기록이 아직 없으면 `note` 가 null 이다. */
export type Loaded = { note: Note | null } | { failed: string; replaced: boolean };

export async function loadNote(card: Element): Promise<Loaded> {
  const url = `${NOTES}?order_id=${encodeURIComponent(attr(card, 'data-order-id'))}&drawing_key=${encodeURIComponent(attr(card, 'data-key'))}`;
  try {
    const response = await fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
    const body = await response.json().catch(() => null) as Answer | null ?? {};
    if (body.success === true && body.data) return { note: body.data.note ?? null };
    return { failed: reasonOf(body, UNREAD), replaced: isReplaced({ data: body }) };
  } catch {
    return { failed: OFFLINE, replaced: false };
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

/** 보냈는데 답을 받지 못한 저장. 저장됐는지 알 수 없다. */
export interface Unanswered {
  objects: string;
  options: SaveOptions;
}

export interface Draft {
  card: Element;
  /** 처음 받은 기록의 번호. 그사이 다른 곳에서 저장했으면 서버가 거절한다. */
  version: number;
  objects: InkObject[];
  /** 바로 앞 저장이 답을 받지 못했으면 그것. */
  unanswered: Unanswered | null;
}

/** 저장한 결과. 답을 받지 못했으면 다음 저장 때 돌려줄 것을 함께 준다. */
export interface Saved {
  sent: Sent;
  unanswered: Unanswered | null;
  /** 앞의 저장을 다시 보내 맞춘 번호. 이어서 보낸 저장이 실패해도 다음에는 이 번호로 보낸다. */
  version?: number;
}

export const isTooLarge = (objects: InkObject[]): boolean => JSON.stringify(objects).length > MAX_LETTERS;

const idsOf = ({ card }: Draft): object => ({ order_id: Number(attr(card, 'data-order-id')), drawing_key: attr(card, 'data-key') });

function erasing(draft: Draft): SaveOptions {
  const body = JSON.stringify({ ...idsOf(draft), seen_version: draft.version });
  return { method: 'DELETE', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body, timeoutMs: WAIT_MS };
}

/** 기록은 폼 칸의 한도보다 클 수 있어 파일로 보낸다. 그림을 만들지 못하면 null. */
async function writing(draft: Draft, ink: Ink): Promise<SaveOptions | null> {
  const { w, h } = ink.base();
  const payload = JSON.stringify({ ...idsOf(draft), objects: draft.objects, base_w: w, base_h: h, seen_version: draft.version });
  const picture = await ink.toPng();
  if (!picture) return null;
  const form = new FormData();
  form.append('payload', new Blob([payload], { type: 'application/json' }), 'payload.json');
  form.append('ink', picture, 'ink.png');
  return { method: 'PUT', credentials: 'same-origin', body: form, timeoutMs: SAVE_MS };
}

const isCut = ({ status, kind }: Sent): boolean => status === 0 || kind === 'network' || kind === 'timeout';

async function sendOnce(unanswered: Unanswered): Promise<Saved> {
  const sent = await send(unanswered.options);
  return { sent, unanswered: isCut(sent) ? unanswered : null };
}

/** 다 지웠으면 저장된 기록을 없앤다. */
async function sendNew(draft: Draft, ink: Ink): Promise<Saved> {
  const options = draft.objects.length ? await writing(draft, ink) : erasing(draft);
  return options ? sendOnce({ objects: JSON.stringify(draft.objects), options }) : { sent: { status: 500 }, unanswered: null };
}

/**
 * 답을 받지 못한 저장이 있으면 그것부터 똑같이 다시 보내 번호를 맞춘다.
 * 안 그러면 그 뒤에 더 쓴 것이 '다른 곳에서 먼저 저장했다'고 거절된다.
 */
export async function saveNote(draft: Draft, ink: Ink): Promise<Saved> {
  try {
    if (!draft.unanswered) return await sendNew(draft, ink);
    const again = await sendOnce(draft.unanswered);
    const { ok, data } = again.sent;
    if (!ok || data?.success !== true || draft.unanswered.objects === JSON.stringify(draft.objects)) return again;
    const version = Number(data.data?.note?.version) || 0;
    return { ...await sendNew({ ...draft, version }, ink), version };
  } catch {
    return { sent: { status: 500 }, unanswered: null };
  }
}

export function whyFailed({ status, kind, data }: Sent): string {
  if (kind === 'timeout') return NO_ANSWER;
  if (status === 0 || kind === 'network') return OFFLINE;
  return reasonOf(data ?? {}, FAILED);
}
