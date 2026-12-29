/** 보낸 요청의 본문을 읽고, 값을 더해 다시 보낼 요청을 만든다. */

export type Args = Parameters<typeof fetch>;
export type Values = Record<string, unknown>;

const KEY = 'idempotency_key';
const KEY_HEADER = 'Idempotency-Key';

export function urlOf([input]: Args): string {
  return typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
}

export function isWrite([input, init]: Args): boolean {
  const method = init?.method ?? (input instanceof Request ? input.method : 'GET');
  return !['GET', 'HEAD', 'OPTIONS'].includes(String(method).toUpperCase());
}

function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  return typeof crypto.randomUUID === 'function' ? crypto.randomUUID() : `hold-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function parseObject(text: string): Values | null {
  try {
    const value = JSON.parse(text) as unknown;
    return value && typeof value === 'object' && !Array.isArray(value) ? value as Values : null;
  } catch {
    return null; // JSON 이 아닌 본문은 칸을 더할 수 없다
  }
}

const isForm = (init: RequestInit | undefined): boolean => new Headers(init?.headers).get('Content-Type')?.includes('urlencoded') ?? false;

/** 본문의 값. 읽을 수 없는 모양이면 null 이다. */
export function valuesOf([input, init]: Args): Values | null {
  if (input instanceof Request) return null; // 이미 보낸 본문은 다시 읽을 수 없다
  const body = init?.body;
  if (body === undefined || body === null || body === '') return {};
  if (body instanceof FormData || body instanceof URLSearchParams) return Object.fromEntries(body.entries());
  if (typeof body !== 'string') return null;
  return isForm(init) ? Object.fromEntries(new URLSearchParams(body)) : parseObject(body);
}

function withValues(args: Args, values: Values): BodyInit {
  const body = args[1]?.body;
  if (!(body instanceof FormData || body instanceof URLSearchParams || isForm(args[1]))) return JSON.stringify({ ...valuesOf(args), ...values });
  const form = body instanceof FormData ? new FormData() : new URLSearchParams();
  const sent = typeof body === 'string' ? new URLSearchParams(body) : body as FormData | URLSearchParams;
  sent.forEach((value: string | File, name: string) => { (form as FormData).append(name, value as string); });
  for (const [name, value] of Object.entries(values)) (form as FormData).set(name, String(value));
  return form;
}

/**
 * 같은 요청에 `added` 를 더한다. 본문을 읽을 수 없으면 null 이다.
 * 창을 보는 동안 시간 제한이 지났을 수 있어 `signal` 은 빼고, 다른 요청이므로 한 번만 처리하게 하는 열쇠도 새로 만든다.
 */
export function requestWith(args: Args, added: Values): Args | null {
  const values = valuesOf(args);
  if (!values) return null;
  const [input, init = {}] = args;
  const { signal: _signal, ...rest } = init;
  const headers = new Headers(init.headers);
  const key = newKey();
  if (headers.has(KEY_HEADER)) headers.set(KEY_HEADER, key);
  const body = withValues(args, { ...added, ...(KEY in values ? { [KEY]: key } : {}) });
  if (typeof body === 'string' && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  return [input, { ...rest, headers, body }];
}
