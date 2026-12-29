/** 기사님 문의 하나를 보이는 상자. 답하지 않은 문의에는 답을 적는 칸이 있다. */

import { add, chip, make, orderLink } from '../dom';
import { openFix } from '../entries/override';
import { INQUIRIES_URL, refreshInquiries } from '../inquiry-list';
import { RequestFailed, request } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Inquiry, Person } from '../types';
import { shortDay, weekday, won } from '../words';
import { findLine } from './inquiry-line';
import { koreanToday, textButton } from './small-table';

const MAX_ANSWER = 1000;
const MIN_PHONE_DIGITS = 8;

/** 보내지 않은 답. 창을 다시 그려도 남게 문의 번호마다 적어 둔다. */
const drafts = new WeakMap<Tab, Map<number, string>>();

function draftsOf(tab: Tab): Map<number, string> {
  const saved = drafts.get(tab) ?? new Map<number, string>();
  drafts.set(tab, saved);
  return saved;
}

export function icon(className: string): HTMLElement {
  const node = make('i', className);
  node.setAttribute('aria-hidden', 'true');
  return node;
}

/** 서버가 준 한국 시각을 짧게 적는다. 오늘이면 날짜 대신 '오늘'이다. */
function stampText(stamp: string | null | undefined): string {
  const [, day, time] = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})/.exec(stamp ?? '') ?? [];
  if (!day) return '';
  return `${day === koreanToday() ? '오늘' : shortDay(day)} ${time}`;
}

function phoneOf(person: Person): string {
  const phone = String(person.phone || person.worker_phone || person.tel || '').replace(/[^0-9+-]/g, '');
  return phone.replace(/\D/g, '').length >= MIN_PHONE_DIGITS ? phone : '';
}

/** 답을 적는 칸과 단추. */
interface ReplyForm {
  text: HTMLTextAreaElement;
  buttons: HTMLButtonElement[];
  note: HTMLElement;
}

function say({ note }: ReplyForm, text: string, bad = false): void {
  note.textContent = text;
  note.hidden = !text;
  note.classList.toggle('is-bad', bad);
}

function lock({ buttons }: ReplyForm, locked: boolean): void {
  for (const button of buttons) button.disabled = locked;
}

async function save(tab: Tab, inquiry: Inquiry, answer: string, redraw: () => void): Promise<void> {
  await request('PUT', `${INQUIRIES_URL}/${encodeURIComponent(inquiry.id)}`, { answer });
  draftsOf(tab).delete(inquiry.id);
  // 저장한 답에는 답한 사람의 이름이 없어 목록을 다시 받는다.
  await refreshInquiries(tab, tab.state.month);
  redraw();
  toast(tab.root, '기사님 폰으로 답을 보냈습니다.');
}

async function send(tab: Tab, inquiry: Inquiry, form: ReplyForm, redraw: () => void): Promise<void> {
  const answer = form.text.value.trim();
  if (!answer) {
    say(form, '답을 적어 주세요.', true);
    form.text.focus();
    return;
  }
  lock(form, true);
  say(form, '보내는 중입니다…');
  try {
    await save(tab, inquiry, answer, redraw);
  } catch (error) {
    say(form, (error as Error).message, true);
    lock(form, false);
    if (!(error instanceof RequestFailed) || error.status !== 409) return;
    // 다른 사람이 먼저 답했다. 그 답이 보이게 다시 받는다.
    await refreshInquiries(tab, tab.state.month).catch(() => undefined);
    redraw();
  }
}

function whyLocked(tab: Tab, isFound: boolean): string {
  if (!canWrite(tab, null)) return '마감한 달은 고칠 수 없습니다.';
  return isFound ? '일 마감한 날은 고칠 수 없습니다. 일 마감을 먼저 풀어 주세요.' : '이 문의의 시공 줄을 표에서 찾지 못했습니다.';
}

function fixButton(tab: Tab, person: Person, inquiry: Inquiry): HTMLButtonElement {
  const found = findLine(person, inquiry.line_ref ?? {});
  if (found && canWrite(tab, found.day)) {
    const { day, line } = found;
    return textButton('s-ipq-btn', '자수 고치기', () => openFix(tab, {
      target: 'ITEM', person, day, line, auto: line.auto_amount, current: line.amount, entryId: line.override_entry_id, mode: line.override_mode,
    }));
  }
  const button = textButton('s-ipq-btn', '자수 고치기', () => undefined);
  button.disabled = true;
  button.title = whyLocked(tab, !!found);
  return button;
}

function phoneLink(phone: string): HTMLAnchorElement {
  const link = make('a', 's-ipq-btn');
  link.href = `tel:${phone}`;
  return add(link, icon('fas fa-phone'), ' 기사님께 전화');
}

function answerBox(tab: Tab, inquiry: Inquiry): HTMLTextAreaElement {
  const saved = draftsOf(tab);
  const text = make('textarea', 's-ipq-ta');
  text.placeholder = '답을 적으면 기사님 폰 알림으로 갑니다';
  text.maxLength = MAX_ANSWER;
  text.value = saved.get(inquiry.id) ?? '';
  text.addEventListener('input', () => { saved.set(inquiry.id, text.value); });
  return text;
}

function addReplyForm(box: HTMLElement, tab: Tab, person: Person, inquiry: Inquiry, redraw: () => void): void {
  const form: ReplyForm = { text: answerBox(tab, inquiry), buttons: [], note: make('div', 's-ipq-say') };
  form.note.hidden = true;
  form.buttons.push(
    textButton('s-ipq-btn s-ipq-btn--p', '답 보내기', () => { void send(tab, inquiry, form, redraw); }),
    fixButton(tab, person, inquiry),
  );
  const phone = phoneOf(person);
  add(box, form.text, add(make('div', 's-ipq-btns'), ...form.buttons, phone ? phoneLink(phone) : null), form.note);
}

function answerOf({ answer, answered_at, answered_by_name }: Inquiry): HTMLElement {
  const when = answered_at ? ` · ${stampText(answered_at)}` : '';
  return add(make('div', 's-ipq-ans'),
    make('div', 's-ipq-anstx', answer ?? ''),
    make('div', 's-ipq-ansby', `답한 사람 ${answered_by_name || '회계팀'}${when}`));
}

/** 물은 날 · 주문 · 고객 · 제품 · 금액. 줄을 고르지 않은 문의는 "12월 전체"처럼 쓴다. */
function aboutLine(tab: Tab, { line_ref: target, customer_name: customer }: Inquiry): HTMLElement {
  const line = make('div', 's-ipq-about');
  if (!target?.day) return add(line, `${Number(tab.state.month.slice(5, 7))}월 전체`);
  add(line, `${shortDay(target.day)} (${weekday(target.day)})`);
  if (target.order_id) add(line, ' · ', orderLink(target.order_id), customer ? ` ${customer} 고객님` : null);
  if (target.item_name) add(line, ` · ${target.item_name}`);
  if (target.amount !== null && target.amount !== undefined) add(line, ` · ${won(target.amount)}원`);
  return line;
}

/** `redraw` 는 답을 보낸 뒤 창에 있는 문의를 모두 다시 그린다. */
export function inquiryBox(tab: Tab, person: Person, inquiry: Inquiry, redraw: () => void): HTMLElement {
  const isOpen = inquiry.status === 'OPEN';
  const box = make('div', `s-ipq${isOpen ? '' : ' is-done'}${tab.state.askId === inquiry.id ? ' is-ask' : ''}`);
  box.setAttribute('data-inquiry', String(inquiry.id));
  const who = add(make('span', 's-ipq-who'), icon('far fa-comment-dots'), ` ${person.worker} 기사님 문의 · ${stampText(inquiry.created_at)}`);
  const reason = inquiry.reason_label ? ` · ${inquiry.reason_label}` : null;
  add(box, add(make('div', 's-ipq-head'), who, reason, !isOpen && chip('답함', 'ok')), aboutLine(tab, inquiry));
  if (inquiry.message) add(box, make('div', 's-ipq-msg', `"${inquiry.message}"`));
  if (isOpen) addReplyForm(box, tab, person, inquiry, redraw);
  else add(box, answerOf(inquiry));
  return box;
}
