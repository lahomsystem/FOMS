/** 네이버에서 새로 받아오기. 부탁은 한 번만 보내고, 끝나거나 실패하면 다시 누를 수 있어야 한다. */

import { describe, expect, it } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, json, page } from '../support/server';
import type { Server } from '../support/server';
import {
  answerWith, asked, CHANNEL, choose, openChannel, PROGRESS, seen, SYNC, SYNCED, tap, wait,
} from './channel-screen';

const BUTTON = '[data-settlement-ch-sync-btn]';
const NOTICE = '[data-settlement-ch-sync-state] .s-ch-notice';
const SETTLED = '[data-settlement-ch-kpi="settled"] .s-ch-kpi-value';

/** 부탁은 받아 주지만 워커가 아직 시작하지 않은 서버. */
function acceptSync(server: Server): void {
  server.on(SYNC, () => json({ success: true, data: { queued: true } }));
  server.on(PROGRESS, () => json({ success: true, data: null }));
}

const locked = (shell: HTMLElement): boolean => need<HTMLButtonElement>(shell, BUTTON).disabled;

describe('지금 동기화', () => {
  it('여러 번 눌러도 한 번만 부탁하고, 기다리는 동안 단추를 잠근다', async () => {
    const { shell, server } = await openChannel({ prepare: acceptSync });
    need(shell, BUTTON).click();
    expect(textOf(shell, NOTICE)).toBe('동기화를 요청하는 중입니다…');
    need(shell, BUTTON).dispatchEvent(new MouseEvent('click', { bubbles: true }));
    await wait();
    expect(server.sentTo(SYNC).map(({ body }) => body)).toEqual([{}]);
    expect(textOf(shell, NOTICE)).toBe('동기화를 요청했습니다. 보통 1분쯤 걸립니다 — 진행 상황을 아래에 표시합니다.');
    expect(locked(shell)).toBe(true);
  });

  it('이미 기다리는 동기화가 있으면 그렇게 알리고 반영을 살핀다', async () => {
    const { shell, server } = await openChannel({ prepare: acceptSync });
    server.on(SYNC, () => json({ success: true, data: { queued: false } }));
    await tap(shell, BUTTON);
    expect(textOf(shell, NOTICE)).toBe('이미 대기 중인 동기화가 있습니다. 반영을 확인합니다.');
    expect(locked(shell)).toBe(true);
  });

  it.each([
    ['503', json({ success: false }, 503), '지금은 동기화할 수 없습니다. 잠시 뒤 다시 시도하세요.'],
    ['500', json({ success: false, error: '워커가 꺼져 있습니다' }, 500), '워커가 꺼져 있습니다'],
    ['오류 화면', page(502), '서버 응답 오류 (HTTP 502)'],
    ['끊김', cut, '동기화 요청에 실패했습니다. 잠시 후 다시 시도하세요.'],
  ])('부탁이 실패하면(%s) 까닭을 알리고 단추를 풀어 다시 누를 수 있다', async (_, answer, notice) => {
    const { shell, server } = await openChannel();
    server.on(SYNC, () => answer);
    await tap(shell, BUTTON);
    expect(textOf(shell, `${NOTICE}.s-ch-notice--error`)).toBe(notice);
    await tap(shell, BUTTON);
    expect(server.sentTo(SYNC)).toHaveLength(2);
  });

  it('조건을 바꿔 다시 받으면 지난 안내를 거둔다', async () => {
    const { shell, server } = await openChannel();
    server.on(SYNC, () => page(500));
    await tap(shell, BUTTON);
    await choose(shell, '[data-settlement-ch-basis]', 'complete');
    expect([asked(server).length, shell.querySelector(NOTICE)]).toEqual([2, null]);
  });
});

describe('반영되기를 기다리는 동안', () => {
  it('진행은 2초마다, 자료가 바뀌었는지는 10초마다 묻는다', async () => {
    const { shell, server } = await openChannel({ prepare: acceptSync });
    await tap(shell, BUTTON);
    const counts = async (ms: number): Promise<number[]> => {
      await wait(ms);
      return [server.sentTo(PROGRESS).length, asked(server).length - 1];
    };
    expect([await counts(1990), await counts(20), await counts(2000), await counts(6000)])
      .toEqual([[0, 0], [1, 0], [2, 0], [5, 1]]);
  });

  it('자료가 바뀌면 숫자를 다시 그리고 기다리기를 끝낸다', async () => {
    const { shell, server } = await openChannel({ prepare: acceptSync });
    await tap(shell, BUTTON);
    answerWith(server, { sync: { ...SYNCED, rev: 'r2' }, kpi: { settled_amount: 7_000 } });
    await wait(10_000);
    expect([textOf(shell, NOTICE), textOf(shell, SETTLED), locked(shell)])
      .toEqual(['동기화가 반영되어 화면을 다시 읽었습니다.', '₩7,000', false]);
    const before = server.requests.length;
    await wait(30_000);
    expect(server.requests).toHaveLength(before);
  });

  it('자료가 바뀌지 않으면 열다섯 번까지만 살피고 그만둔다', async () => {
    const { shell, server } = await openChannel({ prepare: acceptSync });
    await tap(shell, BUTTON);
    await wait(149_000);
    expect(locked(shell)).toBe(true);
    await wait(60_000);
    expect([asked(server).length - 1, locked(shell), textOf(shell, `${NOTICE}.s-ch-notice--error`)]).toEqual([
      15, false, '3분 안에 반영되지 않았습니다. 워커가 밀렸을 수 있으니 잠시 뒤 새로고침하세요.',
    ]);
  });

  it('살피다가 끊기면 알리고 단추를 푼다', async () => {
    const { shell, server } = await openChannel({ prepare: acceptSync });
    await tap(shell, BUTTON);
    server.on(CHANNEL, () => cut);
    await wait(10_000);
    expect([textOf(shell, `${NOTICE}.s-ch-notice--error`), locked(shell)]).toEqual(['반영 확인 중 통신에 실패했습니다.', false]);
  });

  it('다른 화면으로 옮기면 더 묻지 않는다', async () => {
    const { shell, server } = await openChannel({ prepare: acceptSync });
    await tap(shell, BUTTON);
    shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    const before = server.requests.length;
    await wait(30_000);
    expect(server.requests).toHaveLength(before);
  });
});

describe('아직 받아오지 않은 지난 기간', () => {
  const BANNER = '#foms-settle-ch-bar .s-ch-backfill';
  const BACKFILL = '[data-settlement-ch-backfill-btn]';

  it.each([
    ['2026-09-30', true, '이 구간 앞쪽 2026-09-30 ~ 2026-09-30 은 아직 받아오지 않았습니다(적재 구간 2026-10-01 ~ 2026-12-30). 받아오면 약 2분 걸립니다.'],
    ['2026-12-10', true, '이 구간 앞쪽 2026-12-10 ~ 2026-12-14 은 아직 받아오지 않았습니다(적재 구간 2026-12-15 ~ —). 받아오면 약 1분 걸립니다.'],
    ['2026-10-01', false, ''],
  ])('첫날이 %s 이면 받아 둔 첫날과 견줘 띠를 보인다: %s', async (from, shown, text) => {
    const coverage = from === '2026-12-10' ? { coverage_from: '2026-12-15', coverage_to: null } : {};
    const { shell } = await openChannel({ range: `${from}..2026-12-31`, data: { sync: { ...SYNCED, ...coverage } } });
    expect([seen(shell, BANNER), textOf(shell, BANNER).replace(' 이 구간 받아오기', '').replace('이 구간 받아오기', '')])
      .toEqual([shown, text]);
  });

  it('한 번도 받아온 적이 없으면 띠 대신 첫 동기화를 권한다', async () => {
    const { shell } = await openChannel({ range: '2026-09-01..2026-12-31', data: { sync: { ...SYNCED, never: true } } });
    expect(seen(shell, BANNER)).toBe(false);
  });

  it('누르면 그 첫날부터 받아 달라고 부탁하고, 10분까지 기다린다', async () => {
    const { shell, server } = await openChannel({ range: '2026-06-16..2026-12-31', prepare: acceptSync });
    need(shell, BACKFILL).click();
    expect([textOf(shell, NOTICE), textOf(shell, BANNER)]).toEqual([
      '2026-06-16 부터 받아오기를 요청하는 중입니다…',
      '받아오는 중입니다… 워커가 창을 나눠 순서대로 받아옵니다. 반영되면 화면을 다시 읽습니다.',
    ]);
    await wait();
    expect(server.sentTo(SYNC).map(({ body }) => body)).toEqual([{ backfill_from: '2026-06-16' }]);
    expect(textOf(shell, NOTICE)).toBe('받아오기를 요청했습니다. 워커가 받아오는 동안 최대 10분간 반영을 확인합니다(예상 약 5분).');
    await wait(599_000);
    expect(locked(shell)).toBe(true);
    await wait(2_000);
    expect([asked(server).length - 1, textOf(shell, NOTICE)]).toEqual([
      60, '10분 안에 반영되지 않았습니다. 워커가 밀렸을 수 있으니 잠시 뒤 새로고침하세요.',
    ]);
    expect(textOf(shell, BACKFILL)).toBe('이 구간 받아오기');
  });

  it('동기화가 도는 동안에는 눌러도 또 부탁하지 않는다', async () => {
    const { shell, server } = await openChannel({ range: '2026-09-01..2026-12-31', prepare: acceptSync });
    await tap(shell, BUTTON);
    await tap(shell, BACKFILL);
    expect(server.sentTo(SYNC).map(({ body }) => body)).toEqual([{}]);
  });
});
