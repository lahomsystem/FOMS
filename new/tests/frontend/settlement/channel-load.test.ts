/** 네이버 탭이 자료를 받는 일. 언제 묻고, 못 받으면 무엇을 보이는지. */

import { describe, expect, it } from 'vitest';
import { setShell, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { answerTo, asked, CHANNEL, openChannel, seen, SYNCED, tap, wait } from './channel-screen';

const SETTLED = '[data-settlement-ch-kpi="settled"] .s-ch-kpi-value';
const NOTES = ['loading', 'error', 'empty'].map((name) => `[data-settlement-ch-${name}]`);
const CARDS = ['kpi', 'daily', 'waterfall', 'deposit', 'reconcile', 'ledger-switch', 'ledger'];

const shownNotes = (shell: HTMLElement): string[] => NOTES.filter((selector) => seen(shell, selector));
const shownCards = (shell: HTMLElement): string[] => CARDS.filter((name) => seen(shell, `#foms-settle-ch-${name}`));

describe('언제 묻는지', () => {
  it('탭을 열 때 처음 한 번만 묻고, 다시 열 때는 받아 둔 것을 보인다', async () => {
    const { shell, server } = await openChannel({ tab: 'summary' });
    expect(asked(server)).toEqual([]);
    for (const tab of ['channel', 'summary', 'channel']) {
      setShell(shell, { tab });
      await wait();
    }
    expect(asked(server)).toEqual([{
      channel: 'NAVER', basis: 'expect', from: '2026-11-16', to: '2026-12-30', granularity: 'day',
      ledger: 'case', page: '1', per_page: '60',
    }]);
  });

  it('위쪽 기간을 바꾸면 연 탭만 첫 쪽부터 다시 묻는다', async () => {
    const { shell, server } = await openChannel({ tab: 'summary', range: '2026-12-01..2026-12-31' });
    setShell(shell, { range: '2026-11-01..2026-11-30' });
    await wait();
    expect(asked(server)).toEqual([]);
    setShell(shell, { tab: 'channel' });
    await wait();
    setShell(shell, { range: '2026-10-01..2026-10-31' });
    await wait();
    expect(asked(server).map(({ from, to, page: number }) => [from, to, number]))
      .toEqual([['2026-11-01', '2026-11-30', '1'], ['2026-10-01', '2026-10-31', '1']]);
    expect(textOf(shell, '[data-settlement-ch-axis-note]'))
      .toBe('2026-10-01 ~ 2026-10-31 · 정산 예정일 기준 · 매출 인식(완료일)과 다릅니다');
  });
});

describe('받는 동안과 받은 뒤', () => {
  it('받는 동안 기다리라고 알리고, 받으면 거둔다', async () => {
    const slow = delayed();
    const { shell, server } = await openChannel({ prepare: (at) => at.on(CHANNEL, () => slow.reply) });
    expect(shownNotes(shell)).toEqual(['[data-settlement-ch-loading]']);
    slow.send(answerTo(server.sentTo(CHANNEL)[0]!));
    await wait();
    expect([shownNotes(shell), shownCards(shell)]).toEqual([[], CARDS]);
  });

  it('조건을 바꾼 뒤 늦게 온 옛 답과 옛 오류는 버린다', async () => {
    const [first, second] = [delayed(), delayed()];
    const { shell, server } = await openChannel();
    server.on(CHANNEL, () => first.reply);
    setShell(shell, { range: '2026-11-01..2026-11-30' });
    await wait();
    server.on(CHANNEL, () => second.reply);
    setShell(shell, { range: '2026-10-01..2026-10-31' });
    await wait();
    server.on(CHANNEL, (sent) => answerTo(sent, { kpi: { settled_amount: 3_000 } }));
    setShell(shell, { range: '2026-09-01..2026-09-30' });
    await wait();
    first.send(json({ success: false }, 500));
    second.send(answerTo(server.sentTo(CHANNEL)[2]!, { kpi: { settled_amount: 990_000 } }));
    await wait();
    expect([textOf(shell, SETTLED), shownNotes(shell)]).toEqual(['₩3,000', []]);
  });

  it('한 번도 동기화하지 않았으면 0원 대신 비어 있다고 알린다', async () => {
    const { shell } = await openChannel({ data: { sync: { never: true }, kpi: {} } });
    expect([shownNotes(shell), textOf(shell, SETTLED)]).toEqual([['[data-settlement-ch-empty]'], '—']);
    expect(textOf(shell, '#foms-settle-ch-reconcile')).toBe('대사 대상 없음 · 아직 동기화되지 않았습니다');
    expect(textOf(shell, '#foms-settle-ch-ledger .s-ch-empty b')).toBe('아직 동기화되지 않았습니다');
  });
});

describe('못 받았을 때', () => {
  it.each([
    ['권한 없음', json({ success: false }, 403), '이 화면을 볼 권한이 없습니다. 회계팀 권한을 관리자에게 요청하세요.'],
    ['로그인 풀림', json({ success: false }, 401), '로그인이 풀렸습니다. 페이지를 새로고침한 뒤 다시 시도하세요.'],
    ['서버가 까닭을 줌', json({ success: false, error: '조회 기간이 너무 깁니다' }, 400), '조회 기간이 너무 깁니다'],
    ['오류 화면', page(502), '서버 응답 오류 (HTTP 502)'],
    ['끊김', cut, '정산 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.'],
  ])('%s: 까닭을 알리고 옛 숫자를 감춘다', async (_, answer, text) => {
    const { shell, server } = await openChannel();
    server.on(CHANNEL, () => answer);
    setShell(shell, { range: '2026-11-01..2026-11-30' });
    await wait();
    expect([shownNotes(shell), shownCards(shell)]).toEqual([['[data-settlement-ch-error]'], []]);
    expect(textOf(shell, '[data-settlement-ch-error-detail]')).toBe(text);
  });

  it('다시 받으면 감췄던 숫자를 되살린다', async () => {
    const { shell, server } = await openChannel({ prepare: (at) => at.on(CHANNEL, () => cut) });
    server.on(CHANNEL, (sent) => answerTo(sent));
    setShell(shell, { range: '2026-11-01..2026-11-30' });
    await wait();
    expect([shownNotes(shell), shownCards(shell)]).toEqual([[], CARDS]);
  });
});

describe('맨 위의 동기화 줄', () => {
  const HEAD = '[data-settlement-ch-sync-state]';
  const AGO = { last_run_at: '2026-12-14T22:30:00Z', last_ok_at: '2026-12-13T01:30:00Z' };

  it.each([
    ['정상', {}, 'ok', '최종 동기화 12-16 05:30 (5시간 전)', '상태 OK'],
    ['오래됨', { stale: true, stale_after_hours: 26, ...AGO }, 'stale',
      '최종 동기화 12-13 10:30 (3일 전)', '26시간 넘게 갱신되지 않았습니다 — 예정 실행(매일 05:30)을 넘겼습니다. 아래 숫자는 그 시점의 값입니다.'],
    ['실패', { ...AGO, failed: true, last_error: '열쇠 만료' }, 'failed',
      '동기화 실패 — 27시간 전 · 오류: 열쇠 만료', '마지막 성공 12-13 10:30 기준 값입니다.'],
    ['성공한 적 없음', { failed: true, last_run_at: null, last_ok_at: null }, 'failed',
      '동기화 실패 — 시각 미상 · 오류: 사유 미상', '성공한 실행이 아직 없습니다 — 아래 숫자는 비어 있거나 부분 적재일 수 있습니다.'],
    ['처음', { never: true }, 'never', '아직 한 번도 동기화되지 않았습니다',
      '[지금 동기화]를 눌러 첫 적재를 시작하세요. 아래 숫자는 모두 비어 있는 상태입니다.'],
  ])('%s', async (_, sync, dot, title, detail) => {
    const { shell } = await openChannel({ data: { sync: { ...SYNCED, ...sync } } });
    expect([seen(shell, `${HEAD} .s-ch-dot--${dot}`), textOf(shell, `${HEAD} b`), textOf(shell, `${HEAD} .s-ch-sync-sub`)])
      .toEqual([true, title, detail]);
  });

  it('받아 둔 구간과 더 바뀌지 않는 구간을 적는다', async () => {
    const { shell } = await openChannel();
    expect(textOf(shell, `${HEAD} .s-ch-sync-lines`)).toContain('적재 구간 2026-10-01 ~ 2026-12-30 · 롤링 재조회 45일');
    expect(textOf(shell, `${HEAD} .s-ch-sync-lines`)).toContain('부가세 자료는 2026-11-30까지 제공');
    await tap(shell, '[data-settlement-ch-ledger="vat"]');
    expect(textOf(shell, '.s-ch-banner b')).toBe('부가세 자료는 전월 말일까지 제공됩니다.');
  });
});
