/** 그 달에 기사님이 보낸 문의를 받아 두고, 답하지 않은 문의가 있으면 확인 끝을 누르기 전에 한 번 더 묻는다. */

import { openDialog } from './dialog';
import { make } from './dom';
import { request } from './server';
import type { Tab } from './state';
import type { Inquiry, Person } from './types';
import { showWaiting } from './waiting';

export const INQUIRIES_URL = '/api/installer-pay/inquiries';
/** 받아 둔 문의를 다시 받지 않고 쓰는 시간. */
const FRESH_MS = 5000;

/** 한 달에 온 문의. */
export interface InquiryBook {
  readonly month: string;
  /** 아직 한 번도 못 받았으면 null 이다. */
  list: Inquiry[] | null;
  receivedAt: number;
  loading: Promise<InquiryBook> | null;
}

const books = new WeakMap<Tab, InquiryBook>();

/** 마지막으로 받은 달의 문의. */
export function lastBook(tab: Tab): InquiryBook | undefined {
  return books.get(tab);
}

/** 방금 받아서 다시 받지 않아도 된다. */
export function isFresh(book: InquiryBook): boolean {
  return !!book.list && Date.now() - book.receivedAt < FRESH_MS;
}

function bookOf(tab: Tab, month: string): InquiryBook {
  const last = books.get(tab);
  if (last?.month === month) return last;
  const book = { month, list: null, receivedAt: 0, loading: null };
  books.set(tab, book);
  return book;
}

async function load(tab: Tab, book: InquiryBook): Promise<InquiryBook> {
  try {
    const { data } = await request<{ inquiries?: Inquiry[]; waiting?: Inquiry[] }>('GET', `${INQUIRIES_URL}?${new URLSearchParams({ month: book.month })}`);
    book.list = data?.inquiries || [];
    book.receivedAt = Date.now();
    showWaiting(tab, data?.waiting || []);
    return book;
  } finally {
    book.loading = null;
  }
}

/** 그 달의 문의를 다시 받는다. 같은 달을 받는 중이면 그 답을 함께 기다린다. */
export function refreshInquiries(tab: Tab, month: string): Promise<InquiryBook> {
  const book = bookOf(tab, month);
  book.loading ??= load(tab, book);
  return book.loading;
}

/** 한 기사님이 물었고 아직 답하지 않은 문의를 먼저 온 것부터 준다. */
export function waitingOf(book: InquiryBook | undefined, person: Pick<Person, 'worker_key'>): Inquiry[] {
  return (book?.list ?? [])
    .filter((inquiry) => inquiry.worker_key === person.worker_key && inquiry.status === 'OPEN')
    .sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)) || a.id - b.id);
}

async function countUnanswered(tab: Tab, person: Person): Promise<number> {
  const { month } = tab.state;
  const last = bookOf(tab, month);
  const book = isFresh(last) ? last : await refreshInquiries(tab, month);
  return waitingOf(book, person).length;
}

/** 답하지 않은 문의가 있으면 물어보는 창을 열고 true 를 준다. 문의를 못 받았으면 묻지 않는다. */
export async function askIfUnanswered(tab: Tab, person: Person, box: HTMLInputElement, goOn: () => Promise<void>): Promise<boolean> {
  const waiting = await countUnanswered(tab, person).catch(() => 0);
  if (!waiting) return false;
  // 묻는 동안에는 상자를 꺼 둔다. 창을 그냥 닫으면 그대로 남는다.
  box.checked = false;
  openDialog(tab, {
    title: '답을 안 한 문의가 있습니다',
    context: [`${person.worker} 기사님`],
    okText: '그래도 확인 끝',
    build: (body) => {
      body.appendChild(make('p', 's-ip-hint', `아직 답을 하지 않은 문의가 ${waiting}건 있습니다. 그래도 확인 끝으로 할까요?`));
    },
    onOk: goOn,
  });
  return true;
}
