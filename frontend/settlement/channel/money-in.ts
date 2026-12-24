/** 돈이 어디로 들어오는지와, 일별 · 건별 합계가 서로 맞는지. */

import { fill, make } from '../lib/dom';
import { formatCount } from '../lib/money';
import type { Dashboard, Deposit } from './model';
import { cardHead, emptyBox, note, signed } from './parts';
import { isNumber, wonText } from './text';

/** 충전금으로 깎은 금액은 통장에 찍히지 않아 계좌 입금과 나눠 적는다. */
function depositItem(deposit: Deposit): HTMLElement {
  const { method, amount } = deposit;
  const isCharge = (method ?? '').toUpperCase() === 'CHARGE_AMT';
  const badge = isCharge
    ? make('span', 's-ch-badge s-ch-badge--charge', '통장 미기록')
    : make('span', 's-ch-badge s-ch-badge--account', method ? '통장 입금' : '입금 방식 미정');
  const account = [deposit.bank_label || deposit.bank_type, deposit.account_no_masked, deposit.depositor_name];
  return make('div', isCharge ? 's-ch-dep s-ch-dep--charge' : 's-ch-dep', [
    make('div', 's-ch-dep-head', [make('b', '', deposit.method_label || method || '방식 미상'), badge]),
    make('div', 's-ch-dep-meta', account.filter(Boolean).join(' · ') || '계좌 정보 없음'),
    make('div', signed('s-ch-dep-amt', amount), [
      wonText(amount), make('span', 's-ch-dep-cnt', ` (${formatCount(deposit.count)}건)`),
    ]),
  ]);
}

export function drawDeposits(host: HTMLElement, { deposit_channels: deposits, sync }: Dashboard): void {
  const head = cardHead('입금 채널', '계좌 입금과 충전금 상계를 나눠 봅니다');
  if (!deposits.length) {
    fill(host, head, emptyBox(sync, '이 기간에 입금 채널 정보가 없습니다.'));
    return;
  }
  fill(host, head, make('div', 's-ch-deps', deposits.map(depositItem)),
    note('이 금액은 실제 계좌 입금과 자동으로 대사되지 않습니다. 충전금 상계는 통장에 기록되지 않는 차감입니다.'));
}

/** 견줄 것이 없는 까닭. 0원과 0원이 같다고 맞다고 하면 자료가 빈 것을 놓친다. */
function nothingToMatch({ reconcile, sync }: Dashboard): string {
  if (sync.never) return '대사 대상 없음 · 아직 동기화되지 않았습니다';
  if (reconcile.daily_total || reconcile.case_total) return '';
  return '대사 대상 없음 · 이 기간에 일별·건별 정산 행이 없습니다';
}

export function drawReconcile(host: HTMLElement, data: Dashboard): void {
  const nothing = nothingToMatch(data);
  if (nothing) {
    fill(host, make('div', 's-ch-recon s-ch-recon--empty', [make('div', 's-ch-recon-line', nothing)]));
    return;
  }
  const { diff, daily_total: daily, case_total: cases } = data.reconcile;
  const ok = diff === 0;
  const line = make('div', 's-ch-recon-line', [
    make('span', '', '결제 정산 금액(paySettleAmount) 기준'), make('span', '', `일별 합계 ${wonText(daily)}`),
    make('span', 's-ch-recon-vs', 'vs'), make('span', '', `건별 합계 ${wonText(cases)}`),
    make('span', 's-ch-recon-vs', '→'),
    make('b', signed('s-ch-recon-diff', diff), isNumber(diff) ? `차이 ${wonText(diff)}` : '차이 미상'),
    ok ? make('span', 's-ch-badge s-ch-badge--ok', '대사 일치')
      : make('span', 's-ch-badge s-ch-badge--warn', '대사 불일치'),
  ]);
  fill(host, make('div', ok ? 's-ch-recon s-ch-recon--ok' : 's-ch-recon s-ch-recon--warn', [line, note(ok
    ? '같은 기간을 일별 API 와 건별 API 로 각각 합산한 값입니다. 두 값이 같으면 적재가 온전합니다.'
    : '두 API 의 합이 다릅니다. 적재 누락이거나 소급 변경입니다 — 예외 원장에서 확인하세요.')]));
}
