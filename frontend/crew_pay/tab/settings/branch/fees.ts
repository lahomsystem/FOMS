/** 지사 카드의 월 운영비용: "언제부터 얼마" 표와 바꾸기 창. */

import type { FeeSetting } from '../../branch/types';
import { openDialog } from '../../dialog';
import { add, chip, make } from '../../dom';
import { field, fieldHelp, monthInput, numberInput, textArea } from '../../fields';
import type { Tab } from '../../state';
import { isMonth, readWon, won } from '../../words';
import { actions, button, cell, settingTable } from '../kit';
import { byFrom, monthText, thisMonth } from './common';
import type { BranchCard } from './common';

const NEED_WHY = '까닭을 적어 주세요.';

function removeButton(card: BranchCard, fee: FeeSetting): HTMLButtonElement {
  const remove = button('지우기', '', { tone: 'sm', edits: true });
  remove.setAttribute('aria-label', `${monthText(fee.from)}부터 쓰는 운영비용 지우기`);
  remove.addEventListener('click', () => {
    card.fees = card.fees.filter((one) => one !== fee);
    paintFees(card);
  });
  return remove;
}

function feeRow(card: BranchCard, fee: FeeSetting, isNow: boolean): HTMLTableRowElement {
  const reason = fee.reason ? make('span', 's-ipb-why', fee.reason) : null;
  return add(
    make('tr'),
    cell('', `${monthText(fee.from)}부터 `, isNow ? chip('지금 금액', 'ok') : null, reason),
    cell('num', make('b', '', `${won(fee.amount)}원`)),
    cell('num', removeButton(card, fee)),
  );
}

export function paintFees(card: BranchCard): void {
  const body = card.section.querySelector('[data-ipb-fees]') as HTMLElement;
  const month = thisMonth();
  body.textContent = '';
  card.fees.sort(byFrom);
  const now = card.fees.find((fee) => fee.from <= month);
  add(body, ...card.fees.map((fee) => feeRow(card, fee, fee === now)));
  if (card.fees.length) return;
  const none = cell('s-ip-set-muted', '아직 정하지 않았습니다.');
  none.colSpan = 3;
  add(body, add(make('tr'), none));
}

interface FeeBoxes {
  from: HTMLInputElement;
  amount: HTMLInputElement;
  why: HTMLTextAreaElement;
}

function drawFields(body: HTMLElement, { from, amount, why }: FeeBoxes): void {
  add(body, field('언제부터', from), field('한 달 금액', amount, '원'), field('바꾼 까닭 (꼭 적어 주세요)', why),
    fieldHelp('설정을 저장해야 바뀝니다. 한 달만 다르게 드리려면 정산서의 운영비용 금액을 눌러 주세요.'));
}

/** 같은 달부터 쓰는 금액은 새것으로 바꾼다. 저장하지 않은 내용이 있다고도 알린다. */
function putFee(card: BranchCard, { from, amount, why }: FeeBoxes): void {
  const money = readWon(amount.value);
  if (!isMonth(from.value)) throw new Error('언제부터 쓸지 달을 골라 주세요.');
  if (money === null || Number.isNaN(money)) throw new Error('한 달 금액을 0 이상의 숫자로 적어 주세요.');
  const others = card.fees.filter((fee) => fee.from !== from.value);
  card.fees = [...others, { from: from.value, amount: money, reason: why.value.trim() }];
  paintFees(card);
  card.section.dispatchEvent(new Event('change', { bubbles: true }));
}

function openFee(tab: Tab, card: BranchCard, month: string): void {
  const latest = [...card.fees].sort(byFrom)[0];
  const from = monthInput(month);
  from.classList.add('s-ip-set-in', 's-ipb-month');
  from.setAttribute('aria-label', '언제부터');
  const boxes: FeeBoxes = { from, amount: numberInput(latest ? latest.amount : '', '원'), why: textArea('', '예) 새해부터 운영비용을 올리기로 함') };
  openDialog(tab, {
    title: '운영비용 바꾸기',
    context: [{ bold: card.name, text: latest ? ` · 지금 정한 금액 ${won(latest.amount)}원` : '' }],
    okText: '넣기',
    check: () => boxes.why.value.trim() ? '' : NEED_WHY,
    build: (body) => { drawFields(body, boxes); },
    onOk: () => { putFee(card, boxes); },
  });
}

export function feePart(tab: Tab, card: BranchCard, month: string, calc: HTMLElement): HTMLDivElement {
  const { table } = settingTable(['언제부터', '#한 달 금액', ''], 'data-ipb-fees');
  const change = button('운영비용 바꾸기', 'data-ipb-fee-open');
  change.addEventListener('click', () => { openFee(tab, card, month); });
  return add(make('div', 's-ipb-col'), make('h4', '', '월 운영비용'),
    make('p', 's-ip-set-help', '달마다 한 번 정산서에 들어갑니다. 부가세 별도입니다.'), table, actions(change), calc);
}
