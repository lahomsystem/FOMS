/** 표 머리의 진행 막대와 마감 알약, 표 아래의 마감 띠. 한 해를 볼 때는 숨긴다. */

import { add, chip, make, need } from '../dom';
import type { Parts } from '../parts';
import { sayClosing } from '../state';
import type { Tab } from '../state';
import type { Closing, Month } from '../types';
import { koreanDay, monthLabel, won } from '../words';
import { ACT } from './buttons';
import { drawDayClose } from './day-close';
import { blockText, noticeText } from './notices';
import { unpaidPeople } from './paid';

const MONTH_ONLY = ['progtxt', 'progbar', 'closebadge', 'footbar'];
const CHECKED_ALL = "모두 확인했습니다. 마감하면 금액을 더 고칠 수 없고, 기사님 폰에도 '마감'으로 보입니다.";

/** 이 달에 일한 사람과 확인을 끝낸 사람, 돈을 드린 사람의 수. */
interface Counts {
  people: number;
  checked: number;
  paid: number;
  allPaid: boolean;
}

function countsOf({ people, checked, paid }: Closing): Counts {
  const all = Number(people) || 0;
  const paidCount = Number(paid) || 0;
  return { people: all, checked: Number(checked) || 0, paid: paidCount, allPaid: all > 0 && paidCount >= all };
}

function button(text: string, act: string, disabled: boolean): HTMLButtonElement {
  const node = make('button', 's-ip-btn s-ip-btn--sm', text);
  node.type = 'button';
  node.setAttribute(ACT, act);
  node.disabled = disabled;
  return node;
}

function drawProgress({ root }: Tab, { people, checked }: Counts): void {
  need(root, 'progtxt').textContent = `${won(people)}명 중 ${won(checked)}명 확인 끝`;
  const bar = need(root, 'progbar');
  bar.style.setProperty('--done', `${people ? Math.round(100 * checked / people) : 0}%`);
  bar.setAttribute('role', 'progressbar');
  bar.setAttribute('aria-label', '확인 끝 진행');
  bar.setAttribute('aria-valuemin', '0');
  bar.setAttribute('aria-valuemax', String(people));
  bar.setAttribute('aria-valuenow', String(checked));
}

function lastPaidDay({ state }: Tab): string {
  const times = (state.data?.people ?? []).map((person) => person.paid_at ?? '');
  return koreanDay(times.sort().pop());
}

function reopenButton(canReopen: boolean): HTMLButtonElement {
  const node = button('마감 풀기', 'reopen', !canReopen);
  if (!canReopen) node.title = '돈을 드린 기사님이 있어 마감을 풀 수 없습니다.';
  return node;
}

function paidChip(tab: Tab, { people, paid, allPaid }: Counts): HTMLElement {
  return chip(allPaid ? `돈 드림 · ${lastPaidDay(tab)}` : `${won(people)}명 중 ${won(paid)}명 돈 드림`, 'info');
}

/** 마감한 달의 표시와 단추. 마감 풀기는 관리자에게만 보인다. */
function closedBar(tab: Tab, closing: Closing, counts: Counts): HTMLElement {
  const { paid, allPaid } = counts;
  return add(
    make('span', 's-ip-closebar'),
    chip(`${monthLabel(tab.state.month)} 마감함`, 'ok'),
    paid ? paidChip(tab, counts) : null,
    tab.isAdmin && reopenButton(!!closing.can_reopen),
    button(allPaid ? '돈 드림 표시함' : '돈 드림 표시', 'paid-all', allPaid || !unpaidPeople(tab).length),
    make('span', 's-ip-who2', tab.isAdmin ? '마감 풀기는 관리자에게만 보입니다' : '마감 풀기는 관리자만 할 수 있습니다'),
    paid ? make('span', 's-ip-paidnote', '고칠 것은 다음 달 조정 줄로 들어갑니다') : null,
  );
}

function drawBadge(tab: Tab, { closed }: Month, closing: Closing, counts: Counts): void {
  const box = need(tab.root, 'closebadge');
  box.textContent = '';
  add(box, closed ? closedBar(tab, closing, counts) : chip(`${monthLabel(tab.state.month)} 마감 전`, 'warn'));
}

function closedText({ people, paid, allPaid }: Counts): string {
  if (allPaid) return '돈을 드린 달입니다. 고칠 것은 다음 달 조정 줄로 들어갑니다.';
  if (paid) return `마감했습니다. ${won(people)}명 중 ${won(paid)}명에게 돈을 드렸습니다. 고칠 것은 다음 달 조정 줄로 들어갑니다.`;
  return '마감했습니다. 돈을 드리기 전이면 관리자가 마감을 풀고 고친 뒤 다시 마감할 수 있습니다.';
}

/** 마감을 막는 까닭. 몇 명 남았는지는 앞에 따로 적으니 뺀다. */
function whyBlocked({ summary }: Month, closing: Closing, left: number): string {
  return (closing.blocked ?? [])
    .filter(({ code }) => !(left && code === 'NOT_CHECKED'))
    .map((block) => blockText(block, closing, summary))
    .filter(Boolean).join(' · ');
}

function drawFoot({ root }: Tab, data: Month, closing: Closing, counts: Counts): void {
  const close = need<HTMLButtonElement>(root, 'closebtn');
  close.hidden = !!data.closed;
  close.disabled = !!data.closed || !closing.can_close;
  const message = need(root, 'footmsg');
  message.textContent = data.closed ? closedText(counts) : '';
  if (data.closed) return;
  const left = Math.max(0, counts.people - counts.checked);
  if (left) add(message, make('b', '', `아직 ${won(left)}명 남았습니다`), ' 모두 확인해야 마감할 수 있습니다.');
  else add(message, CHECKED_ALL);
  const why = whyBlocked(data, closing, left);
  if (why) add(message, ' ', make('span', 's-ip-why', why));
}

function drawNotices({ root }: Tab, closing: Closing, isYear: boolean): void {
  const notices = closing.notices ?? [];
  const box = need(root, 'notices');
  box.textContent = '';
  add(box, ...notices.map((notice) => make('li', '', noticeText(notice))));
  box.hidden = isYear || !notices.length;
}

function drawMonth(tab: Tab, data: Month, closing: Closing): void {
  const counts = countsOf(closing);
  need(tab.root, 'ckhead').textContent = data.closed ? '돈 드림' : '확인 끝';
  drawProgress(tab, counts);
  drawBadge(tab, data, closing, counts);
  drawFoot(tab, data, closing, counts);
}

function draw(tab: Tab): void {
  const { boxes, parts, root, state } = tab;
  const isYear = state.mode === 'year';
  const data = state.data ?? {};
  const closing = data.closing ?? {};
  parts.detail.placeTop();
  for (const name of MONTH_ONLY) need(root, name).hidden = isYear;
  boxes.grid.classList.toggle('is-closed', !isYear && !!data.closed);
  need(root, 'hint-open').hidden = !!data.closed;
  need(root, 'hint-closed').hidden = !data.closed;
  drawNotices(tab, closing, isYear);
  if (!isYear) drawMonth(tab, data, closing);
  drawDayClose(tab);
  sayClosing(tab, state.closeMessage?.text ?? '', state.closeMessage?.bad);
  parts.charts.draw();
}

export function barPart(tab: Tab): Parts['closing'] {
  return { draw: () => { draw(tab); } };
}
