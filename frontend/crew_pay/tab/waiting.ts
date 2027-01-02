/** 답을 기다리는 기사님 문의를 표 위 띠와 이름 옆 알약으로 보이고, 누르면 그 시공비 줄로 간다. */

import { add, make } from './dom';
import { personOf } from './state';
import type { Tab } from './state';
import type { Inquiry } from './types';
import { shortDay } from './words';

/** 어느 달이든 답을 기다리는 문의. 먼저 온 것이 앞이다. */
const lists = new WeakMap<Tab, Inquiry[]>();

/** 다른 달로 간 횟수. 연달아 누르면 마지막 것만 연다. */
const turns = new WeakMap<Tab, number>();

/** 답을 기다리는 문의 가운데 화면에서 고른 것. */
export function askedInquiry(tab: Tab): Inquiry | undefined {
  return lists.get(tab)?.find(({ id }) => id === tab.state.askId);
}

export const monthText = (month: string): string => `${Number(month.slice(5, 7))}월`;

/** 지금 보는 화면에서 다시 받지 않고 창을 열 수 있는가. */
function isHere(tab: Tab, { month, worker_key: workerKey }: Inquiry): boolean {
  const { state } = tab;
  return state.shown && state.mode === 'month' && state.month === month && state.status === 'all' && !!personOf(tab, workerKey);
}

/** 문의의 달로 옮겨 그 기사님 창을 열고 그 줄로 내려간다. */
export async function goInquiry(tab: Tab, inquiry: Inquiry): Promise<void> {
  const { parts, state } = tab;
  const { id, month, worker_key: workerKey } = inquiry;
  Object.assign(state, { askId: id, askSeen: false, askPressed: true } satisfies Partial<Tab['state']>);
  parts.issues.hide();
  if (isHere(tab, inquiry)) {
    parts.detail.open(workerKey);
    return;
  }
  parts.detail.close();
  Object.assign(state, { status: 'all', pendingOpen: workerKey } satisfies Partial<Tab['state']>);
  const turn = (turns.get(tab) ?? 0) + 1;
  turns.set(tab, turn);
  await parts.filters.showMonth(month);
  if (turn === turns.get(tab)) state.pendingOpen = '';
}

/** "12/09 · 자수가 다릅니다". 날을 고르지 않은 문의는 "12월 전체"다. */
function askText({ line_ref: target, month, reason_label: reason }: Inquiry): string {
  return [target?.day ? shortDay(target.day) : `${monthText(month)} 전체`, reason].filter(Boolean).join(' · ');
}

function askButton(tab: Tab, inquiry: Inquiry, className: string, text = ''): HTMLButtonElement {
  const button = make('button', className, text);
  button.type = 'button';
  button.title = inquiry.message ?? '';
  button.addEventListener('click', () => { void goInquiry(tab, inquiry); });
  return button;
}

/** 이름 옆의 '문의 n건'. 보고 있는 달의 것만 센다. 표를 다시 그릴 때마다 부른다. */
export function markWaiting(tab: Tab): void {
  const { boxes, state } = tab;
  for (const pill of boxes.rows.querySelectorAll('.s-ipw-pill')) pill.remove();
  if (state.mode === 'year') return;
  const ofMonth = (lists.get(tab) ?? []).filter(({ month }) => month === state.month);
  for (const row of boxes.rows.querySelectorAll('tr[data-settlement-ip-row]')) {
    const asked = ofMonth.filter(({ worker_key: key }) => key === row.getAttribute('data-settlement-ip-row'));
    const [first] = asked;
    if (!first) continue;
    row.querySelector('.s-ip-name')?.append(askButton(tab, first, 's-ip-chip s-ip-chip--rose s-ip-issuechip s-ipw-pill', `문의 ${asked.length}건`));
  }
}

function listBox(tab: Tab, inquiries: readonly Inquiry[]): HTMLElement {
  const box = make('section', 's-ipw');
  box.setAttribute('aria-label', '답을 기다리는 기사님 문의');
  const buttons = inquiries.map((inquiry) => add(askButton(tab, inquiry, 's-ipw-go'), make('b', '', inquiry.worker_name), ` ${askText(inquiry)}`));
  return add(box, make('strong', 's-ipw-title', `답을 기다리는 문의 ${inquiries.length}건`), add(make('div', 's-ipw-list'), ...buttons));
}

/** 새로 받은 문의로 띠와 알약을 다시 그린다. 띠에는 어느 달을 보든 모든 문의가 있다. */
export function showWaiting(tab: Tab, inquiries: Inquiry[]): void {
  lists.set(tab, inquiries);
  tab.root.querySelector('.s-ipw')?.remove();
  markWaiting(tab);
  tab.parts.detail.askWithoutPanel();
  if (inquiries.length) tab.boxes.message.after(listBox(tab, inquiries));
}
