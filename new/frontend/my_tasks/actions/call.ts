/** 처리 주소에 보내고 답을 한 모양으로 맞춘다. */

const CUT_OFF = '연결이 끊겼습니다. 잠시 뒤 다시 눌러 주세요.';
const LOGGED_OUT = '로그인이 풀렸습니다. 새로고침한 뒤 다시 로그인해 주세요.';
const NOT_DONE = '처리하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

export type Fields = Record<string, unknown>;

export interface Answer {
  ok: boolean;
  /** 연결이 끊겼으면 0. */
  status: number;
  /** 거절된 까닭. */
  message: string;
  fields: Fields;
}

export function failed(message: string, status = 0): Answer {
  return { ok: false, status, message, fields: {} };
}

/** 답이 JSON 이 아니면 null. */
async function fieldsOf(response: Response): Promise<Fields | null> {
  try {
    return (await response.json()) as Fields | null;
  } catch {
    return null;
  }
}

async function ask(url: string, init: RequestInit): Promise<Answer> {
  let response: Response;
  try {
    response = await fetch(url, { credentials: 'same-origin', ...init });
  } catch {
    return failed(CUT_OFF);
  }
  // 로그인이 풀리면 서버가 로그인 화면으로 돌려보낸다.
  if (response.status === 401 || (response.redirected && new URL(response.url).pathname === '/login')) return failed(LOGGED_OUT, 401);
  const fields = (await fieldsOf(response)) ?? {};
  const message = String(fields.error || fields.message || NOT_DONE);
  return { ok: response.ok && fields.success === true, status: response.status, message, fields };
}

export function read(url: string): Promise<Answer> {
  return ask(url, { headers: { Accept: 'application/json' } });
}

export function send(url: string, body: Fields): Promise<Answer> {
  return ask(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  });
}

export function sendFile(url: string, file: File): Promise<Answer> {
  const body = new FormData();
  body.append('file', file, file.name);
  return ask(url, { method: 'POST', body });
}
