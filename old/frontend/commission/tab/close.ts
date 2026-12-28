/**
 * 달 마감: 위 줄의 [마감]을 누르면 미리 보기로 확인 창을 채우고, [마감하기]로 그 달을 굳힌다.
 * 마감 기록 단추의 듣는 곳도 여기서 한 번에 단다.
 */

import { find, make, need } from '../lib/dom';
import { toggleDetail } from './closing-detail';
import { cancelClosing, loadClosings, markPaid } from './closings';
import { closeDialog, openDialog } from './dialog';
import { monthOk, won } from './format';
import { load } from './load';
import { request } from './server';
import { freelancerName, notice, type Tab, type Totals } from './state';

interface Skipped {
  reason_text?: string;
}

interface Preview {
  lines?: unknown[];
  totals?: Totals;
  tax_type?: string;
  adjust_count?: number;
  adjust_total?: number;
  adjust_skipped?: Skipped[];
  waiting_counts?: { WAIT_COST?: number; WAIT_RATE?: number };
  can_close?: boolean;
  block_reason?: string;
}

function dialogParts(tab: Tab) {
  const dialog = find<HTMLDialogElement>(tab.root, '[data-settlement-cm-close-dialog]');
  if (!dialog) return null;
  const q = (name: string): HTMLElement => need(dialog, `[data-settlement-cm-close-${name}]`);
  return {
    dialog,
    title: q('title'),
    sum: q('sum'),
    waiting: q('waiting'),
    msg: q('msg'),
    confirm: need<HTMLButtonElement>(dialog, '[data-settlement-cm-close-confirm]'),
  };
}

type Dialog = NonNullable<ReturnType<typeof dialogParts>>;

function say(view: Dialog, text: string): void {
  view.msg.textContent = text || '';
  view.msg.hidden = !text;
}

/** 마감 단추는 지급 기준(시공 완료)에서만 보인다. */
export function syncCloseButton(tab: Tab): void {
  const button = find(tab.root, '[data-settlement-cm-close-open]');
  if (button) button.hidden = tab.state.basis !== 'completion';
}

function sumRow(list: HTMLElement, label: string, value: string): void {
  list.append(make('dt', '', label), make('dd', '', value));
}

/** 조정 합은 더하면 "+", 빼면 "−" 를 붙인다. */
function signedWon(value: unknown): string {
  const amount = Number(value) || 0;
  let sign = '';
  if (amount > 0) sign = '+';
  else if (amount < 0) sign = '−';
  return sign + won(Math.abs(amount));
}

/** 조정하지 않는 주문을 까닭별로 센 한 문장. 없으면 빈 글이다. */
function skippedText(list: Skipped[] | undefined): string {
  const counts = new Map<string, number>();
  for (const skipped of list || []) {
    const key = skipped.reason_text || '다시 셀 수 없는 주문';
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  if (!counts.size) return '';
  return `${Array.from(counts, ([key, count]) => `${key} ${count}건`).join(' · ')}은 조정하지 않아요.`;
}

function waitingText(data: Preview): string {
  const counts = data.waiting_counts || {};
  const parts: string[] = [];
  if (counts.WAIT_COST) parts.push(`시공비 기다리는 ${counts.WAIT_COST}건`);
  if (counts.WAIT_RATE) parts.push(`요율 정할 ${counts.WAIT_RATE}건`);
  const next = parts.length ? `${parts.join(' · ')}은 다음 마감으로 넘어가요.` : '';
  return [next, skippedText(data.adjust_skipped)].filter(Boolean).join(' ');
}

function fillSum(list: HTMLElement, data: Preview): void {
  const totals = data.totals || {};
  list.textContent = '';
  sumRow(list, '건수', `${(data.lines || []).length}건`);
  if (data.adjust_count) sumRow(list, '조정', `${data.adjust_count}건 · 합 ${signedWon(data.adjust_total)}원`);
  sumRow(list, '합계', `${won(totals.gross)}원`);
  if (data.tax_type === 'WITHHOLD_3_3') {
    sumRow(list, '소득세', `${won(totals.tax_income)}원`);
    sumRow(list, '지방소득세', `${won(totals.tax_local)}원`);
  } else if (data.tax_type === 'VAT_10') {
    sumRow(list, '부가세', `${won(totals.vat)}원`);
  }
  sumRow(list, '실지급', `${won(totals.net)}원`);
}

function fillPreview(view: Dialog, data: Preview): void {
  fillSum(view.sum, data);
  const notes = waitingText(data);
  view.waiting.textContent = notes;
  view.waiting.hidden = !notes;
  if (!data.can_close) say(view, data.block_reason || '이 달은 마감할 수 없어요.');
  view.confirm.disabled = !data.can_close;
}

/** 미리 보기가 올 때까지 [마감하기]는 꺼 둔다. */
async function openConfirm(tab: Tab): Promise<void> {
  const view = dialogParts(tab);
  const state = tab.state;
  if (!view || !state.userId || !monthOk(state.month)) return;
  view.title.textContent = `${freelancerName(tab)} ${state.month} 마감`;
  view.sum.textContent = '';
  view.waiting.textContent = '불러오는 중이에요.';
  view.waiting.hidden = false;
  view.confirm.disabled = true;
  say(view, '');
  openDialog(view.dialog);
  const query = new URLSearchParams({ user_id: String(state.userId), month: state.month });
  try {
    const body = await request<Preview>('GET', `${tab.urls.closings}/preview?${query.toString()}`);
    fillPreview(view, body.data || {});
  } catch (error) {
    view.waiting.hidden = true;
    say(view, (error as Error).message);
  }
}

function closeConfirm(tab: Tab): void {
  const view = dialogParts(tab);
  if (view) closeDialog(view.dialog);
}

/** 꺼진 단추로는 보내지 않아 겹쳐 눌러도 한 번만 마감한다. */
async function confirmClose(tab: Tab): Promise<void> {
  const view = dialogParts(tab);
  if (!view || view.confirm.disabled) return;
  const state = tab.state;
  view.confirm.disabled = true;
  try {
    await request('POST', tab.urls.closings, { user_id: Number(state.userId), month: state.month });
    closeConfirm(tab);
    notice(tab, `${state.month} 마감했어요.`, false);
    state.rows = [];
    void load(tab);
    void loadClosings(tab);
  } catch (error) {
    say(view, (error as Error).message);
    view.confirm.disabled = false;
  }
}

function onRecordClick(tab: Tab, target: Element): void {
  const detail = target.closest('[data-settlement-cm-closing-detail]');
  if (detail) {
    toggleDetail(tab, detail);
    return;
  }
  const paid = target.closest('[data-settlement-cm-closing-paid]');
  if (paid) {
    void markPaid(tab, paid.getAttribute('data-settlement-cm-closing-paid') ?? '');
    return;
  }
  const cancel = target.closest('[data-settlement-cm-closing-cancel]');
  if (cancel) void cancelClosing(tab, cancel.getAttribute('data-settlement-cm-closing-cancel') ?? '');
}

function onClick(tab: Tab, target: Element): void {
  if (target.closest('[data-settlement-cm-close-open]')) void openConfirm(tab);
  else if (target.closest('[data-settlement-cm-close-cancel]')) closeConfirm(tab);
  else if (target.closest('[data-settlement-cm-close-confirm]')) void confirmClose(tab);
  else onRecordClick(tab, target);
}

export function bindClose(tab: Tab): void {
  tab.root.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (target instanceof Element && tab.root.contains(target)) onClick(tab, target);
  });
}
