/**
 * 차감 작은 창: 차감 칸(합계)을 누르면 그 줄의 차감 목록과 넣기 칸이 뜬다.
 * 지우지 않고 취소 표시만 하며, 넣거나 취소하면 창을 닫고 표를 다시 읽어 서버 계산에 맞춘다.
 */

import { make, need } from '../lib/dom';
import { closeDialog, openDialog } from './dialog';
import { parseWon, won } from './format';
import { load } from './load';
import { request } from './server';
import { freelancerName, notice, rowOf, type Deduction, type Tab } from './state';

/** 창이 있는 화면의 탭. 창이 없으면 듣는 곳을 달지 않는다. */
type DialogTab = Tab & { els: { dialog: HTMLDialogElement } };

function partsOf(tab: DialogTab) {
  const q = (name: string): HTMLElement => need(tab.els.dialog, `[data-settlement-cm-ded-${name}]`);
  return {
    title: q('title'),
    sub: q('sub'),
    list: q('list'),
    none: q('none'),
    amount: need<HTMLInputElement>(tab.els.dialog, '[data-settlement-cm-ded-amount]'),
    reason: need<HTMLInputElement>(tab.els.dialog, '[data-settlement-cm-ded-reason]'),
    msg: q('msg'),
  };
}

function say(tab: DialogTab, text: string): void {
  const { msg } = partsOf(tab);
  msg.textContent = text || '';
  msg.hidden = !text;
}

function close(tab: DialogTab): void {
  tab.state.dedOrderId = null;
  closeDialog(tab.els.dialog);
}

function deductionItem(deduction: Deduction): HTMLLIElement {
  const button = make('button', 's-ops-btn s-ops-btn--xs', '취소');
  button.type = 'button';
  button.setAttribute('data-settlement-cm-ded-void', String(deduction.id || ''));
  return make('li', '', [
    make('span', 's-cm-ded-amount', `${won(deduction.amount)}원`),
    make('span', 's-cm-ded-reason', deduction.reason || ''),
    button,
  ]);
}

function open(tab: DialogTab, orderId: string): void {
  const row = rowOf(tab, orderId);
  if (!row) return;
  const parts = partsOf(tab);
  tab.state.dedOrderId = orderId;
  parts.title.textContent = `${row.customer_name || '-'} 차감`;
  parts.sub.textContent = `${freelancerName(tab)} 님 수수료에서 빠져요.`;
  parts.list.textContent = '';
  const deductions = row.deductions || [];
  for (const deduction of deductions) parts.list.append(deductionItem(deduction));
  parts.none.hidden = deductions.length > 0;
  parts.amount.value = '';
  parts.reason.value = '';
  say(tab, '');
  openDialog(tab.els.dialog);
  parts.amount.focus();
}

function setBusy(tab: DialogTab, busy: boolean): void {
  tab.state.dedBusy = busy;
  tab.els.dialog.querySelectorAll('button').forEach((button) => { button.disabled = busy; });
}

/** 답이 오기 전에는 다시 보내지 않는다. 실패하면 창을 연 채 까닭을 보인다. */
async function send(tab: DialogTab, url: string, payload: unknown, done: string): Promise<void> {
  if (tab.state.dedBusy) return;
  setBusy(tab, true);
  try {
    await request('POST', url, payload);
    close(tab);
    notice(tab, done, false);
    void load(tab);
  } catch (error) {
    say(tab, (error as Error).message);
  } finally {
    setBusy(tab, false);
  }
}

function orderUrl(tab: DialogTab): string {
  return `${tab.urls.order}${encodeURIComponent(String(tab.state.dedOrderId))}/settlement/`;
}

/** 영업 부서가 고른 프리랜서에게 매기는 차감이라 금액은 음수로 보낸다. */
function addDeduction(tab: DialogTab): void {
  const parts = partsOf(tab);
  const amount = parseWon(parts.amount.value);
  const reason = String(parts.reason.value || '').trim();
  if (!amount) {
    say(tab, '금액을 숫자로 적어 주세요.');
    parts.amount.focus();
    return;
  }
  if (!reason) {
    say(tab, '사유를 적어 주세요.');
    parts.reason.focus();
    return;
  }
  void send(tab, `${orderUrl(tab)}issue`, {
    department: 'SALES',
    amount: -Math.abs(amount),
    reason,
    charge_to_user_id: Number(tab.state.userId),
  }, '차감을 넣었어요.');
}

function voidDeduction(tab: DialogTab, deductionId: string): void {
  if (!deductionId) return;
  const answer = window.prompt('취소 사유를 적어 주세요.');
  if (answer === null) return;
  const reason = String(answer).trim();
  if (!reason) {
    say(tab, '취소 사유를 적어 주세요.');
    return;
  }
  const url = `${orderUrl(tab)}deductions/${encodeURIComponent(deductionId)}/void`;
  void send(tab, url, { reason }, '차감을 취소했어요.');
}

function onClick(tab: DialogTab, target: Element): void {
  const opener = target.closest('[data-settlement-cm-ded]');
  if (opener) {
    open(tab, opener.getAttribute('data-settlement-cm-ded') ?? '');
    return;
  }
  if (target.closest('[data-settlement-cm-ded-close]')) {
    close(tab);
    return;
  }
  if (target.closest('[data-settlement-cm-ded-add]')) {
    addDeduction(tab);
    return;
  }
  const voider = target.closest('[data-settlement-cm-ded-void]');
  if (voider) voidDeduction(tab, voider.getAttribute('data-settlement-cm-ded-void') ?? '');
}

export function bindDeduct(tab: Tab): void {
  if (!tab.els.dialog) return;
  const ready = tab as DialogTab;
  tab.root.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (target instanceof Element && tab.root.contains(target)) onClick(ready, target);
  });
  ready.els.dialog.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.isComposing && (event.target as Element).tagName === 'INPUT') {
      event.preventDefault();
      addDeduction(ready);
    }
  });
}
