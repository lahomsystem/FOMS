/** 서버 흉내. 정해 둔 답을 주고, 화면이 보낸 요청을 차례대로 적는다. */

import { onTestFinished, vi } from 'vitest';

export interface Sent {
  method: string;
  /** 주소에서 물음표 앞부분. */
  path: string;
  query: Record<string, string>;
  body: unknown;
}

type Answer = () => Response;
/** 요청을 보고 답을 고른다. */
export type Reply = (sent: Sent) => Answer | Promise<Answer>;

export function json(body: unknown, status = 200): Answer {
  return () => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

/** 로그인 화면이나 서버 오류 화면처럼 JSON 이 아닌 답. */
export function page(status: number): Answer {
  return () => new Response('<!doctype html><title>안내</title>', { status, headers: { 'Content-Type': 'text/html' } });
}

/** 인터넷이 끊긴 것. */
export function cut(): Response {
  throw new TypeError('Failed to fetch');
}

/** 일부러 늦추는 답. `reply` 를 답으로 정해 두고, 보내고 싶을 때 `send` 를 부른다. */
export function delayed(): { reply: Promise<Answer>; send(answer: Answer): void } {
  let send: (answer: Answer) => void = () => undefined;
  const reply = new Promise<Answer>((resolve) => { send = resolve; });
  return { reply, send: (answer) => send(answer) };
}

function sentOf(input: RequestInfo | URL, init: RequestInit = {}): Sent {
  const url = new URL(String(input), 'https://foms.test');
  return {
    method: init.method ?? 'GET',
    path: url.pathname,
    query: Object.fromEntries(url.searchParams),
    body: typeof init.body === 'string' ? JSON.parse(init.body) : null,
  };
}

export interface Server {
  /** 받은 요청. 먼저 온 것이 앞에 있다. */
  readonly requests: Sent[];
  /** "GET /주소" 의 답을 정한다. 다시 부르면 그다음 요청부터 바뀐다. */
  on(route: string, reply: Reply): void;
  sentTo(route: string): Sent[];
}

/** `fetch` 를 서버 흉내로 바꾼다. 시험이 끝나면 되돌린다. */
export function startServer(): Server {
  const requests: Sent[] = [];
  const replies = new Map<string, Reply>();
  const routeOf = (sent: Sent): string => `${sent.method} ${sent.path}`;
  vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
    const sent = sentOf(input, init);
    requests.push(sent);
    const reply = replies.get(routeOf(sent));
    if (!reply) throw new Error(`답을 정하지 않은 요청입니다: ${routeOf(sent)}`);
    return (await reply(sent))();
  });
  onTestFinished(() => { vi.unstubAllGlobals(); });
  return {
    requests,
    on: (route, reply) => { replies.set(route, reply); },
    sentTo: (route) => requests.filter((sent) => routeOf(sent) === route),
  };
}
