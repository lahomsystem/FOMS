/**
 * 옛 발송 단추 스크립트와 새 스크립트를 같은 띠에서 똑같이 눌러 보고 견준다.
 * 보낸 요청과 그때의 시각 · 뜬 창 · 바뀐 화면을 차례대로 적어 두 쪽이 같은지 본다. 이름과 번호는 모두 지어낸 것이다.
 */

import { expect, vi } from 'vitest';
import oldTemplate from '../../../templates/partials/shared/naver_bulk_dispatch_button.html?raw';
import { nextTurn } from '../support/turn';

export const OLD_MARK = '__fomsNaverBulkDispatchBound';
export const HOME = '/admin/naver-ingest/';
export const SEND = `POST ${HOME}bulk-dispatch`;
export const STATE = `GET ${HOME}bulk-dispatch/state`;

/** 서버 답 하나. `cut` 이면 끊긴 것이고, `html` 이면 JSON 이 아닌 글이다. */
export type Reply = 'cut' | { status?: number; body?: unknown; html?: string };

export interface Setup {
  html: string;
  /** "POST /주소" 마다 답. 여럿이면 차례로 주고 마지막 것을 되풀이한다. */
  answers?: Record<string, Reply | Reply[]>;
  /** 물음 창에서 누를 것. 적지 않으면 '확인'이다. */
  confirms?: boolean[];
  /** 처음에는 스크립트를 싣지 않는다. */
  isLate?: boolean;
}

export interface Side {
  click(selector: string): Promise<void>;
  /** 시계를 돌린다. */
  wait(ms: number): Promise<void>;
  /** 셸처럼 본문만 갈아 끼운다. 스크립트는 다시 돌리지 않는다. */
  swap(html: string): Promise<void>;
  /** 스크립트를 돌린다. */
  run(): Promise<void>;
}

const oldScript = /<script>([\s\S]*)<\/script>/.exec(oldTemplate.replace(/\r\n/g, '\n'))?.[1] ?? '';

export const ok = (data: unknown): Reply => ({ body: { success: true, data } });

function answerOf(reply: Reply): Response {
  if (reply === 'cut') throw new TypeError('Failed to fetch');
  const text = reply.html ?? JSON.stringify(reply.body);
  return new Response(text, { status: reply.status ?? 200 });
}

function stubs(setup: Setup, log: string[]): void {
  const asked: Record<string, number> = {};
  const confirms = [...(setup.confirms ?? [])];
  const started = Date.now();
  vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
    const route = `${init.method ?? 'GET'} ${url}`;
    log.push(`요청 ${Date.now() - started} ${route} ${String(init.body ?? '')} ${JSON.stringify(init.headers ?? {})} ${init.credentials ?? ''}`);
    const known = setup.answers?.[route];
    if (known === undefined) throw new Error(`답을 정하지 않은 요청: ${route}`);
    const list = Array.isArray(known) ? known : [known];
    const at = asked[route] ?? 0;
    asked[route] = at + 1;
    return answerOf(list[Math.min(at, list.length - 1)] as Reply);
  });
  vi.stubGlobal('alert', (text: string) => { log.push(`알림 ${text}`); });
  vi.stubGlobal('confirm', (text: string) => { log.push(`물음 ${text}`); return confirms.length ? confirms.shift() : true; });
}

/**
 * 단추의 글과 잠김은 HTML 만으로는 다 보이지 않아 따로 적는다.
 * 띠가 펼쳐졌는지(`open`)는 견주지 않는다. 브라우저는 단추를 눌러도 띠를 접거나 펼치지 않는데, happy-dom 은 누름이 문서에 닿기 전에 바꾼다.
 */
function pictureOf(): string {
  const buttons = Array.from(document.querySelectorAll('button'), (btn) => `${btn.textContent}|${String(btn.disabled)}`);
  return [document.body.innerHTML.replace(/ data-started="true"| open=""/g, ''), ...buttons].join('\n');
}

async function settle(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

function handOf(log: string[], run: () => Promise<void>): Side {
  const after = async (what: string): Promise<void> => { await settle(); log.push(`── ${what}`, pictureOf()); };
  return {
    async click(selector) {
      const target = document.querySelector(selector);
      if (!target) throw new Error(`화면에 ${selector} 이 없습니다.`);
      const event = new MouseEvent('click', { bubbles: true, cancelable: true });
      target.dispatchEvent(event);
      log.push(`막음 ${String(event.defaultPrevented)}`, pictureOf());
      await after(`누름 ${selector}`);
    },
    async wait(ms) {
      for (let left = ms; left > 0; left -= 500) {
        vi.advanceTimersByTime(Math.min(500, left));
        await settle();
      }
      await after(`${ms}ms 뒤`);
    },
    async swap(html) {
      document.body.innerHTML = html;
      await after('화면 바꿈');
    },
    run,
  };
}

async function play(isOld: boolean, setup: Setup, act: (side: Side) => Promise<void>): Promise<string[]> {
  const log: string[] = [];
  vi.useFakeTimers({ now: new Date('2026-09-15T03:00:00Z'), toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  document.body.innerHTML = setup.html;
  stubs(setup, log);
  const listened = vi.spyOn(document, 'addEventListener');
  const run = async (): Promise<void> => {
    if (isOld) new Function(oldScript)();
    else {
      vi.resetModules();
      await import('../../../frontend/naver_act/main');
    }
  };
  try {
    if (!setup.isLate) await run();
    await act(handOf(log, run));
  } finally {
    listened.mock.calls.forEach(([name, listener]) => { document.removeEventListener(name, listener as EventListener); });
    Reflect.deleteProperty(window, OLD_MARK);
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.useRealTimers();
    document.body.innerHTML = '';
  }
  return log;
}

/** 두 쪽에서 똑같이 해 보고 같은지 본다. 돌려주는 것은 새 쪽이 한 요청과 띄운 창이다. */
export async function same(setup: Setup, act: (side: Side) => Promise<void>): Promise<string[]> {
  const before = await play(true, setup, act);
  const after = await play(false, setup, act);
  expect(after).toEqual(before);
  return after.filter((line) => /^(요청|알림|물음)/.test(line));
}

export const asksOf = (seen: string[], route: string): string[] => seen.filter((line) => line.startsWith('요청') && line.includes(` ${route} `));
