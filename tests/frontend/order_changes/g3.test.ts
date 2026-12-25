/** 바뀐 내역 탭 · 까닭 창 · 까닭 집계: 옛 스크립트와 새 모듈이 같은 일을 하는지 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldHistory from '../../../static/js/orders/order-change-history.js?raw';
import oldReason from '../../../static/js/orders/order-change-reason.js?raw';
import oldStats from '../../../static/js/orders/change-reason-stats.js?raw';
import { nextTurn } from '../support/turn';

type Side = 'old' | 'new';
type Log = unknown[][];
type Answer = object | Error | { status: number; body: object };

let bound: [string, EventListenerOrEventListenerObject][] = [];
let log: Log = [];
let queue: Answer[] = [];
let prompts: (string | null)[] = [];

beforeEach(() => {
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type, listener, options) => {
    bound.push([type, listener as EventListener]);
    real(type, listener as EventListener, options);
  });
});

afterEach(() => {
  clean();
  vi.restoreAllMocks();
});

function clean(): void {
  for (const [type, listener] of bound) document.removeEventListener(type, listener);
  bound = [];
  document.body.innerHTML = '';
  for (const name of ['fomsHub', 'FomsChangeReason', 'fomsCsrfToken']) Reflect.deleteProperty(window, name);
  vi.unstubAllGlobals();
}

function world(answers: Answer[], typed: (string | null)[] = []): void {
  log = [];
  queue = [...answers];
  prompts = [...typed];
  vi.stubGlobal('prompt', (text: string) => { log.push(['prompt', text]); return prompts.shift() ?? null; });
  vi.stubGlobal('alert', (text: string) => log.push(['alert', text]));
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    log.push(['fetch', url, init.method, init.credentials, init.headers, init.body]);
    const answer = queue.shift() ?? new Error('답 없음');
    if (answer instanceof Error) throw answer;
    if ('status' in answer) return new Response(JSON.stringify(answer.body), { status: answer.status });
    return new Response(JSON.stringify(answer));
  });
}

async function turns(): Promise<void> {
  for (let i = 0; i < 8; i += 1) await nextTurn();
}

const shot = (what: string): void => { log.push([what, document.body.innerHTML]); };
const all = <T extends Element = HTMLElement>(selector: string): T[] => [...document.querySelectorAll<T>(selector)];
const press = async (text: string, index = 0): Promise<void> => {
  all('button, summary').filter((button) => button.textContent === text)[index]!.click();
  await turns();
  shot(`눌림 ${text}`);
};

async function both(run: (side: Side) => Promise<void>): Promise<Log> {
  const logs: Log[] = [];
  for (const side of ['old', 'new'] as Side[]) {
    clean();
    await run(side);
    logs.push(log);
  }
  expect(logs[1]).toEqual(logs[0]);
  return logs[1]!;
}

/* ---------- 바뀐 내역 탭 ---------- */

const pane = (orderId = '7', endpoint = '/api/orders/7/field-changes'): string =>
  `<button id="change-history-tab"></button><div id="change-history" data-order-id="${orderId}"${endpoint ? ` data-endpoint="${endpoint}"` : ''}>`
  + '<div data-role="container"><p>자리</p></div></div>';

async function runHistory(side: Side): Promise<void> {
  if (side === 'old') {
    new Function(oldHistory)();
    return;
  }
  vi.resetModules();
  (await import('../../../frontend/order_changes/history/history')).startChangeHistory();
}

async function openTab(): Promise<void> {
  document.querySelector('#change-history-tab')!.dispatchEvent(new Event('shown.bs.tab'));
  await turns();
  shot('탭 열림');
}

const change = (over: object) => ({ id: 1, text: '금액 1 → 2', item: '붙박이장', restorable: true, ...over });
const SETS = {
  success: true,
  data: {
    truncated: true,
    change_sets: [
      {
        at: '12-01 10:00', actor: { name: '홍길동' }, reason: { label: '고객 요청', note: '색 바꿈' }, truncated: 3,
        changes: [change({}), change({ id: 2, restorable: false, reason: '못 되돌림' }), change({ id: 3, item: null, restorable: false }),
          change({ id: 0, item: '서랍장' }), change({ id: 4, first_fill: true })],
      },
      { actor: { username: 'kim' }, reason: { label: '오타' }, changes: [change({ first_fill: true })] },
      { changes: [] },
    ],
  },
};

describe('바뀐 내역', () => {
  it.each<[string, Answer]>([
    ['여러 묶음', SETS],
    ['기록 없음', { success: true, data: { change_sets: [] } }],
    ['몸이 없음', { success: true }],
    ['거절 까닭', { success: false, error: '권한이 없습니다' }],
    ['거절', { success: false }],
    ['연결 끊김', new Error('끊김')],
  ])('%s', async (_name, answer) => {
    await both(async (side) => {
      world([answer, answer]);
      document.body.innerHTML = pane();
      await runHistory(side);
      shot('처음');
      await openTab();
      await openTab();
    });
  });

  it('이미 열린 탭이면 바로 읽고, 주소나 판이 없으면 아무것도 안 한다', async () => {
    for (const [html, active] of [[pane(), true], [pane('7', ''), true], ['<p></p>', false], ['<div id="change-history"><div data-role="container"></div></div>', false]] as const) {
      await both(async (side) => {
        world([SETS]);
        document.body.innerHTML = html;
        if (active) document.querySelector('#change-history-tab')!.classList.add('active');
        await runHistory(side);
        await turns();
        shot('뒤');
      });
    }
  });

  it('주문 번호가 없으면 되돌리기를 붙이지 않는다', async () => {
    await both(async (side) => {
      world([SETS]);
      document.body.innerHTML = pane('');
      await runHistory(side);
      await openTab();
    });
  });

  it.each<[string, Answer, boolean]>([
    ['성공', { success: true }, true],
    ['거절 까닭', { success: false, error: '이미 바뀌었습니다' }, false],
    ['거절', { success: false }, true],
    ['연결 끊김', new Error('끊김'), false],
  ])('되돌리기 %s', async (_name, answer, token) => {
    await both(async (side) => {
      world([SETS, answer, SETS]);
      if (token) Object.assign(window, { fomsCsrfToken: () => '표식' });
      document.body.innerHTML = pane('7/8');
      await runHistory(side);
      await openTab();
      await press('되돌리기');
      await press('취소');
      await press('되돌리기');
      const opener = all<HTMLButtonElement>('button').find((button) => button.textContent === '되돌리기')!;
      opener.disabled = false;
      opener.click();
      shot('두 번 열기');
      await press('되돌리기 실행');
      log.push(['focus', document.activeElement?.outerHTML]);
      all<HTMLInputElement>('input')[0]!.value = '  잘못 적음 ';
      await press('되돌리기 실행');
    });
  });

  it('화면을 갈아 끼우면 새 판에서 다시 읽는다', async () => {
    await both(async (side) => {
      world([SETS, { success: true, data: { change_sets: [] } }]);
      document.body.innerHTML = pane();
      await runHistory(side);
      await openTab();
      document.body.innerHTML = pane('9', '/api/orders/9/field-changes');
      await runHistory(side);
      shot('새 판');
      await openTab();
    });
  });
});

/* ---------- 까닭 집계 ---------- */

const STATS = '<div id="change-reason-stats" data-endpoint="/api/stats"><select data-role="days"><option value="7">7</option><option value="30" selected>30</option></select>'
  + '<div data-role="summary">옛</div><table><tbody data-role="rows"></tbody></table></div>';
const counted = (required: number, attached: number, skipped: number) =>
  ({ success: true, data: { required, attached, skipped, by_code: [{ label: '고객 요청', count: 2 }] } });

async function runStats(side: Side): Promise<void> {
  if (side === 'old') {
    new Function(oldStats)();
    return;
  }
  vi.resetModules();
  (await import('../../../frontend/order_changes/history/stats')).startChangeReasonStats();
}

describe('까닭 집계', () => {
  it.each<[string, Answer]>([
    ['빠진 것 있음', counted(3, 2, 1)],
    ['모두 0', counted(0, 0, 0)],
    ['거절 까닭', { success: false, error: '막힘' }],
    ['거절', { success: false }],
    ['연결 끊김', new Error('끊김')],
  ])('%s', async (_name, answer) => {
    await both(async (side) => {
      world([answer, counted(1, 1, 0)]);
      document.body.innerHTML = STATS;
      await runStats(side);
      await turns();
      shot('처음');
      const select = document.querySelector('select')!;
      select.value = '7';
      select.dispatchEvent(new Event('change'));
      await turns();
      shot('날수 바꿈');
    });
  });

  it('집계 화면이 아니면 아무것도 안 한다', async () => {
    await both(async (side) => {
      world([]);
      await runStats(side);
      shot('뒤');
    });
  });
});

/* ---------- 까닭 창 ---------- */

interface Api { prompt(detail: object): Promise<unknown> }

const CODES = { success: true, data: { codes: [{ code: 'c', label: '고객 요청' }, { code: 'etc', label: '기타', note_required: true }] } };
const api = (): Api => Reflect.get(window, 'FomsChangeReason') as Api;

async function runReason(side: Side): Promise<() => void> {
  if (side === 'old') {
    new Function(oldReason)();
    return () => new Function(oldReason)();
  }
  vi.resetModules();
  const fresh = await import('../../../frontend/order_changes/history/reason');
  fresh.startChangeReason();
  return fresh.startChangeReason;
}

async function ask(detail: object): Promise<void> {
  void api().prompt(detail).then((value) => log.push(['끝', value]));
  await turns();
  shot('물음');
}

async function enter(value: string, key = 'Enter'): Promise<void> {
  const note = document.querySelector<HTMLInputElement>('.foms-reason-note')!;
  note.value = value;
  note.onkeydown!(new KeyboardEvent('keydown', { key }));
  await turns();
  shot(`글쇠 ${key}`);
}

const FULL = { orderId: 7, changeSet: 's1' };
const INLINE = { orderId: 7, changeSet: 's1', mode: 'inline' };
const COLLECT = { orderId: 7, collect: true, title: '지우는 까닭', hint: '골라 주세요' };
const OK = { success: true };

async function reasonRun(answers: Answer[], steps: (restart: () => void) => Promise<void>, typed: (string | null)[] = []): Promise<Log> {
  return both(async (side) => {
    world(answers, typed);
    const restart = await runReason(side);
    log.push(['이름', Object.keys(api())]);
    await steps(restart);
  });
}

describe('까닭 창', () => {
  it.each<[string, Answer]>([
    ['성공', OK],
    ['거절 까닭', { status: 400, body: { success: false, error: '늦었습니다' } }],
    ['거절', { success: false }],
    ['상태만 나쁨', { status: 500, body: OK }],
    ['연결 끊김', new Error('끊김')],
  ])('창에서 고름: %s', async (_name, answer) => {
    await reasonRun([CODES, answer], async () => {
      await ask(FULL);
      await press('고객 요청');
    });
  });

  it('기타는 글을 받아 Enter 로 보낸다', async () => {
    await reasonRun([CODES, OK], async () => {
      await ask(FULL);
      await press('기타');
      await enter('  적음', 'a');
      await enter('  적음');
    });
  });

  it('기타를 두 번 누르면 적은 글로 보낸다', async () => {
    await reasonRun([CODES, OK], async () => {
      await ask(FULL);
      await press('기타');
      document.querySelector<HTMLInputElement>('.foms-reason-note')!.value = '두 번';
      await press('기타');
    });
  });

  it('기타 글을 적다가 다른 까닭을 고르면 글은 안 보낸다', async () => {
    await reasonRun([CODES, OK], async () => {
      await ask(FULL);
      await press('기타');
      document.querySelector<HTMLInputElement>('.foms-reason-note')!.value = '적다 만 글';
      await press('고객 요청');
    });
  });

  it('지우기처럼 값만 받는 창', async () => {
    await reasonRun([CODES], async () => {
      await ask(COLLECT);
      await press('고객 요청');
      await ask(COLLECT);
      await press('기타');
      await enter('까닭');
      await ask(COLLECT);
      await press('취소');
    });
  });

  it('나중에 입력과 새 물음은 앞 약속을 푼다', async () => {
    await reasonRun([CODES], async () => {
      await ask(FULL);
      await ask(FULL);
      await press('나중에 입력');
    });
  });

  it.each<[string, (string | null)[]]>([['적음', ['늦게 옴']], ['그만둠', [null]], ['빈 글', ['']]])('아래 띠: %s', async (_name, typed) => {
    await reasonRun([CODES, OK], async () => {
      await ask(INLINE);
      await press('기타');
      if (document.querySelector('.foms-reason-banner')) await press('닫기');
    }, typed);
  });

  it('아래 띠에서 바로 고른다', async () => {
    await reasonRun([CODES, { success: false }], async () => {
      await ask(INLINE);
      await press('고객 요청');
    });
  });

  it('모자란 값 · 빈 목록 · 목록 실패 뒤 다시', async () => {
    await reasonRun([{ success: false }, CODES], async () => {
      for (const detail of [{}, { orderId: 7 }, { changeSet: 's' }]) await ask(detail);
      await ask(FULL);
      await ask(FULL);
    });
    await reasonRun([{ success: true, data: {} }], async () => { await ask(FULL); await ask(FULL); });
  });

  it('알림 사건으로 열리고, 두 번 시작해도 창은 하나, 화면을 갈아 끼워도 창이 눌린다', async () => {
    await reasonRun([CODES, OK], async (restart) => {
      document.body.innerHTML = '<main>앞 화면</main>';
      restart();
      log.push(['듣는 수', bound.filter(([type]) => type === 'foms:change-reason-required').length]);
      document.dispatchEvent(new CustomEvent('foms:change-reason-required'));
      document.dispatchEvent(new CustomEvent('foms:change-reason-required', { detail: FULL }));
      await turns();
      shot('사건');
      document.querySelector('main')!.remove();
      restart();
      shot('갈아 끼움');
      await press('고객 요청');
    });
  });
});
