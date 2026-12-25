/** 네이버 탭의 입금 채널과 대사, 그리고 요약 탭에 한 줄로 보이는 네이버 정산. */

import { describe, expect, it, vi } from 'vitest';
import type { Dashboard, Deposit, StripAnswer } from '../../../frontend/settlement/channel/model';
import body from '../../../templates/settlement/body.html?raw';
import summary from '../../../templates/settlement/summary.html?raw';
import { need, setShell, textOf, textsOf } from '../support/screen';
import { cut, json, page } from '../support/server';
import { CHANNEL, openChannel, seen, SYNCED, tap, wait } from './channel-screen';

const DEPOSIT = '#foms-settle-ch-deposit';
const RECONCILE = '#foms-settle-ch-reconcile';

describe('입금 채널', () => {
  it.each<[string, Deposit, string[]]>([
    ['계좌로 들어온 돈', {
      method: 'BANK', method_label: '계좌 입금', bank_label: '시험은행', account_no_masked: '***-1234',
      depositor_name: '시험상점', amount: 1_250_000, count: 1200,
    }, ['s-ch-dep', '계좌 입금', '통장 입금', '시험은행 · ***-1234 · 시험상점', '₩1,250,000 (1,200건)']],
    ['충전금으로 깎은 돈', { method: 'charge_amt', amount: -50_000, count: 2 },
      ['s-ch-dep s-ch-dep--charge', 'charge_amt', '통장 미기록', '계좌 정보 없음', '-₩50,000 (2건)']],
    ['방식을 모르는 돈', { amount: null, count: 0 }, ['s-ch-dep', '방식 미상', '입금 방식 미정', '계좌 정보 없음', '— (0건)']],
  ])('%s 은 어디로 들어왔는지와 금액을 적는다', async (_, deposit, texts) => {
    const { shell } = await openChannel({ data: { deposit_channels: [deposit] } });
    const item = need(shell, `${DEPOSIT} .s-ch-dep`);
    expect([item.className, ...textsOf(item, 'b, .s-ch-badge, .s-ch-dep-meta, .s-ch-dep-amt')]).toEqual(texts);
  });

  it('입금 채널이 없으면 없다고 적는다', async () => {
    const { shell } = await openChannel();
    expect(textOf(shell, `${DEPOSIT} .s-ch-empty b`)).toBe('이 기간에 입금 채널 정보가 없습니다.');
  });
});

describe('대사', () => {
  it.each<[string, Dashboard['reconcile'], string[]]>([
    ['두 합계가 같으면', { daily_total: 500, case_total: 500, diff: 0 }, ['s-ch-recon s-ch-recon--ok', '일별 합계 ₩500', '건별 합계 ₩500', '차이 ₩0', '대사 일치']],
    ['1원이라도 다르면', { daily_total: 500, case_total: 501, diff: -1 }, ['s-ch-recon s-ch-recon--warn', '일별 합계 ₩500', '건별 합계 ₩501', '차이 -₩1', '대사 불일치']],
    ['한쪽만 있으면', { daily_total: 500, case_total: 0, diff: null }, ['s-ch-recon s-ch-recon--warn', '일별 합계 ₩500', '건별 합계 ₩0', '차이 미상', '대사 불일치']],
  ])('%s 두 합계와 차이를 적고 맞는지 알린다', async (_, reconcile, [className, ...texts]) => {
    const { shell } = await openChannel({ data: { reconcile } });
    expect(need(shell, `${RECONCILE} .s-ch-recon`).className).toBe(className);
    expect(textsOf(shell, `${RECONCILE} .s-ch-recon-line > :not(.s-ch-recon-vs)`))
      .toEqual(['결제 정산 금액(paySettleAmount) 기준', ...texts]);
  });

  it.each<[string, Partial<Dashboard>, string]>([
    ['둘 다 0원이면', { reconcile: { daily_total: 0, case_total: 0, diff: 0 } }, '대사 대상 없음 · 이 기간에 일별·건별 정산 행이 없습니다'],
    ['한 번도 동기화하지 않았으면', { sync: { never: true }, reconcile: { daily_total: 5, case_total: 5, diff: 0 } }, '대사 대상 없음 · 아직 동기화되지 않았습니다'],
  ])('%s 맞다고 하지 않고 견줄 것이 없다고 적는다', async (_, data, text) => {
    const { shell } = await openChannel({ data });
    expect(textOf(shell, RECONCILE)).toBe(text);
  });
});

const STRIP = '[data-settlement-ch-strip]';
const ANSWER: StripAnswer = {
  channel: 'NAVER', basis_label: '정산 예정일 기준', sync: SYNCED,
  strip: { settled_amount: 214_300_000, expected_amount: -3_890_000, exception_count: 1234, tab_key: 'channel' },
};

/** 요약 탭의 진짜 띠 자리를 화면 틀에 넣는다. 나머지 요약 카드는 이 시험과 상관없다. */
function addStrip(shell: HTMLElement): void {
  const parts = new DOMParser().parseFromString(summary, 'text/html');
  shell.append(document.importNode(need(parts, STRIP), true));
}

/** 네이버 탭을 여는 단추를 화면 틀의 탭 단추로 만들어 넣는다. */
function addTab(shell: HTMLElement): HTMLElement {
  const parts = new DOMParser().parseFromString(body, 'text/html');
  const button = document.importNode(need(parts, '[data-settlement-tab]'), true);
  button.setAttribute('data-settlement-tab', 'channel');
  shell.append(button);
  return button;
}

async function openStrip(answer: StripAnswer = ANSWER) {
  return openChannel({ tab: 'summary', strip: answer, prepare: (_, shell) => addStrip(shell) });
}

describe('요약 탭의 네이버 띠', () => {
  it('오늘 앞뒤의 정산 금액을 짧게 적고, 화면을 여는 동안 한 번만 묻는다', async () => {
    const { shell, server } = await openStrip();
    for (const tab of ['channel', 'summary']) {
      setShell(shell, { tab });
      await wait();
    }
    expect(server.sentTo(CHANNEL).map(({ query }) => query).filter(({ view }) => view === 'strip'))
      .toEqual([{ view: 'strip', channel: 'NAVER', from: '2026-11-16', to: '2026-12-30' }]);
    expect(seen(shell, STRIP)).toBe(true);
    expect(textOf(shell, `${STRIP} .s-ch-strip-axis`)).toBe('정산 예정일 기준 · 네이버');
    expect(textsOf(shell, `${STRIP} .s-ch-strip-item`)).toEqual(['정산 완료₩2억 1,430만', '정산 예정₩-389만', '예외1,234건']);
    expect(textsOf(shell, `${STRIP} .s-ch-neg`)).toEqual(['₩-389만']);
    expect(shell.querySelector(`${STRIP} .s-ch-strip-badge`)).toBeNull();
  });

  it.each([
    ['2026-12-16T01:00:00Z', '(방금 전 기준)'], ['2026-12-15T20:30:00Z', '(5시간 전 기준)'],
    ['2026-12-14T02:00:00', '(47시간 전 기준)'], ['2026-12-13T01:30:00Z', '(3일 전 기준)'],
  ])('자료가 낡았으면 %s 에 받은 것을 %s 으로 알린다', async (stamp, text) => {
    const { shell } = await openStrip({ ...ANSWER, sync: { ...SYNCED, stale: true, last_ok_at: stamp } });
    expect(textOf(shell, `${STRIP} .s-ch-strip-badge`)).toBe(text);
  });

  it('한 번도 동기화하지 않았으면 0원 대신 그렇다고 적는다', async () => {
    const { shell } = await openStrip({ ...ANSWER, sync: { never: true } });
    expect([textsOf(shell, `${STRIP} .s-ch-strip-item`), textOf(shell, `${STRIP} .s-ch-strip-msg`)])
      .toEqual([[], '아직 한 번도 동기화되지 않았습니다']);
  });

  it('[네이버 정산 열기]는 네이버 탭 단추를 대신 누른다', async () => {
    const { shell } = await openStrip();
    const pressed = vi.fn();
    addTab(shell).addEventListener('click', pressed);
    await tap(shell, `${STRIP} .s-ch-strip-open`);
    expect(pressed).toHaveBeenCalledTimes(1);
  });

  it.each([
    ['서버가 거절하면', json({ success: false, error: '권한이 없습니다' }, 403)], ['오류 화면이 오면', page(500)],
    ['인터넷이 끊기면', cut], ['띠의 값이 없으면', json({ success: true, data: { sync: SYNCED } })],
  ])('%s 띠를 감춘 채 아무 말도 하지 않는다', async (_, answer) => {
    const { shell } = await openChannel({ tab: 'summary', prepare: (server, at) => {
      addStrip(at);
      server.on(CHANNEL, () => answer);
    } });
    expect([seen(shell, STRIP), textOf(shell, STRIP)]).toEqual([false, '']);
  });
});
