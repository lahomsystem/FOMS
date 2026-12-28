/** 앱에 남은 녹화 조각을 하나씩 받아 서버로 보낸다. 앱은 다 보낸 뒤에만 조각을 지운다. */
import { type AppMessage, jsonHeaders, post } from './native-app';
import { drawBand, tape } from './rec-band';

export const SID = /^[a-z0-9]{12}$/;
export const SENT = '다 보냈어요';
const TRIES = 3;
/** 앱이 이만큼 안에 조각을 주지 않으면 못 받은 것으로 본다. */
const PULL_WAIT_MS = 8000;

/** 서버가 이 상태로 답하면 다시 보내도 같으므로 바로 그만둔다. */
const REFUSED: Record<number, string> = { 400: '내용이 맞지 않아요', 403: '권한이 없어요', 413: '너무 커요' };

interface Answer {
  ok: boolean;
  /** 서버에 닿지 못했으면 0 이다. */
  status: number;
  data: { success?: unknown; data?: { allowed?: unknown } };
}

/** 조각이 크므로, 끊기면 줄을 세워 두는 공용 저장 함수를 쓰지 않고 바로 보낸다. */
export async function request(url: string, options: RequestInit): Promise<Answer> {
  try {
    const response = await fetch(url, { ...options, credentials: 'same-origin', headers: jsonHeaders() });
    const data = await response.json().catch(() => null) as Answer['data'] | null;
    return { ok: response.ok, status: response.status, data: data ?? {} };
  } catch {
    return { ok: false, status: 0, data: {} };
  }
}

interface Part {
  rows: number;
  gz: string;
}

/** 조각 하나를 못 보낸 까닭. 'gone' 은 앱에 남은 조각이 없음이고, 'refused' 는 다시 보내도 소용없음이다. */
interface Trouble {
  kind: 'lost' | 'gone' | 'refused';
  why?: string;
}

/** 앱의 답을 기다리는 조각. 열쇠는 조각 번호다. */
const waiting = new Map<string, (result: Part | Trouble) => void>(); // noqa: FOMS1 — 앱에 부탁하고 답을 기다리는 동안만 담긴다

function pull(seq: number): Promise<Part | Trouble> {
  return new Promise((resolve) => {
    const settle = (result: Part | Trouble): void => {
      window.clearTimeout(timer);
      waiting.delete(String(seq));
      resolve(result);
    };
    const timer = window.setTimeout(() => settle({ kind: 'lost' }), PULL_WAIT_MS);
    waiting.set(String(seq), settle);
    post({ t: 'rec', op: 'pull', seq });
  });
}

/** 앱이 조각을 보냈다. 기다리던 조각이 아니면 버린다. */
export function takePart({ seq, sid, rows, gz }: AppMessage): void {
  const settle = waiting.get(String(seq));
  if (settle && sid === tape.sid && typeof gz === 'string') settle({ rows: Number(rows) || 0, gz });
}

/** 앱이 조각을 줄 수 없다고 했다. */
export function noParts(): void {
  waiting.forEach((settle) => settle({ kind: 'gone' }));
}

async function trySend(sid: string, seq: number, total: number): Promise<Trouble | null> {
  const part = await pull(seq);
  if ('kind' in part) return part;
  const body = JSON.stringify({ sid, seq, total, rows: part.rows, dev: 'tablet', gz: part.gz });
  const { ok, status, data } = await request('/api/production/pen-rec', { method: 'POST', body });
  if (ok && data.success === true) return null;
  const why = REFUSED[status];
  return why ? { kind: 'refused', why } : { kind: 'lost' };
}

const later = (ms: number): Promise<void> => new Promise((resolve) => { window.setTimeout(resolve, ms); });

/** 조각 하나를 세 번까지 보낸다. 보냈으면 null 이다. */
async function sendPart(sid: string, seq: number, total: number): Promise<Trouble | null> {
  let trouble = await trySend(sid, seq, total);
  for (let tried = 1; tried < TRIES && trouble && trouble.kind !== 'refused'; tried += 1) {
    await later(600 * tried);
    trouble = await trySend(sid, seq, total);
  }
  return trouble;
}

async function sendRest(sid: string, total: number): Promise<Trouble | null> {
  while (tape.sent < total) {
    tape.msg = `보내는 중 ${tape.sent + 1}/${total}`;
    drawBand();
    const trouble = await sendPart(sid, tape.sent, total);
    if (trouble) return trouble;
    tape.sent += 1;
  }
  return null;
}

function onTrouble({ kind, why }: Trouble): void {
  if (kind === 'gone') {
    Object.assign(tape, { chunks: 0, sid: '', msg: '앱에 남은 녹화가 없어요' });
    return;
  }
  tape.failed = true;
  tape.msg = `못 보냈어요${why ? ` (${why})` : ''}`;
}

/** 녹화를 서버로 보낸다. `again` 이면 앞에 보낸 조각은 건너뛰고 이어서 보낸다. */
export async function sendTape(again: boolean): Promise<void> {
  const { sid, chunks: total } = tape;
  if (tape.sending || !SID.test(sid) || total < 1) return;
  if (!again) tape.sent = 0;
  tape.sending = true;
  tape.failed = false;
  const trouble = await sendRest(sid, total);
  tape.sending = false;
  if (trouble) {
    onTrouble(trouble);
  } else {
    tape.msg = SENT;
    post({ t: 'rec', op: 'drop' });
    tape.chunks = 0;
  }
  drawBand();
}
