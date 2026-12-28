/** 내역 창에 기사님 문의를 보인다. 문의한 줄 바로 아래에 상자를 두고, 줄을 못 찾으면 표 위에 모은다. */

import { add, chip, make } from '../dom';
import { inquiriesOf, isFresh, lastBook, refreshInquiries } from '../inquiry-list';
import type { InquiryBook } from '../inquiry-list';
import type { Tab } from '../state';
import type { Inquiry, Person } from '../types';
import { icon, inquiryBox } from './inquiry-box';
import { findRow } from './inquiry-line';

/** 알림에서 온 문의까지 이미 한 번 내려가 본 탭. */
const scrolled = new WeakSet<Tab>();

function clear(panel: HTMLElement): void {
  for (const node of panel.querySelectorAll('.s-ipq-bar, .s-ipq-row, .s-ipq-list')) node.remove();
  for (const row of panel.querySelectorAll('.s-ipq-hl')) row.classList.remove('s-ipq-hl');
}

function barOf(inquiries: readonly Inquiry[]): HTMLElement {
  const count = chip(`기사님 문의 ${inquiries.length}건`, 'rose');
  count.prepend(icon('far fa-comment-dots'));
  const help = inquiries.some(({ status }) => status === 'OPEN')
    ? "답을 기다리는 문의가 있으면 이 기사님 '확인 끝'을 누를 때 한 번 더 묻습니다."
    : '답을 기다리는 문의가 없습니다.';
  return add(make('div', 's-ipq-bar'), count, make('span', 's-ipq-barhelp', help));
}

function boxRow(box: HTMLElement, columns: number): HTMLTableRowElement {
  const cell = add(make('td'), box);
  cell.colSpan = columns;
  return add(make('tr', 's-ipq-row'), cell);
}

/** 상자를 제자리에 둔다. 한 줄에 문의가 여럿이면 먼저 온 것이 위다. */
function placeBoxes(body: HTMLElement, inquiries: readonly Inquiry[], boxOf: (inquiry: Inquiry) => HTMLElement): void {
  const table = body.querySelector('table.s-ipp-det')?.querySelector('tbody');
  const lastUnder = new Map<HTMLTableRowElement, HTMLTableRowElement>();
  const unplaced: HTMLElement[] = [];
  for (const inquiry of inquiries) {
    const box = boxOf(inquiry);
    const row = table && findRow(table, inquiry.line_ref ?? {});
    if (!row) {
      unplaced.push(box);
      continue;
    }
    row.classList.add('s-ipq-hl');
    const added = boxRow(box, row.cells.length);
    (lastUnder.get(row) ?? row).after(added);
    lastUnder.set(row, added);
  }
  if (unplaced.length) body.prepend(add(make('div', 's-ipq-list'), ...unplaced));
}

/** 알림에서 온 문의로 한 번만 내려간다. 그사이 다시 그려져 상자가 떨어졌으면 다음에 그릴 때 내려간다. */
function scrollToAsked(tab: Tab, body: HTMLElement): void {
  const asked = body.querySelector('.s-ipq.is-ask');
  if (!asked || scrolled.has(tab)) return;
  window.setTimeout(() => {
    if (scrolled.has(tab) || !asked.isConnected) return;
    scrolled.add(tab);
    asked.scrollIntoView({ block: 'center' });
  }, 0);
}

/** 지금 열린 창의 기사님과 몸통. */
function openPanel({ boxes, state }: Tab): { person: Person; body: HTMLElement } | null {
  const person = state.data?.people?.find(({ worker_key: key }) => key === state.panelKey);
  const body = boxes.panel.querySelector<HTMLElement>('.s-ipp-panelbody');
  return person && body ? { person, body } : null;
}

function draw(tab: Tab, person: Person, body: HTMLElement, book: InquiryBook): void {
  clear(tab.boxes.panel);
  const inquiries = inquiriesOf(book, person);
  if (!inquiries.length) return;
  body.before(barOf(inquiries));
  placeBoxes(body, inquiries, (inquiry) => inquiryBox(tab, person, inquiry, () => redraw(tab)));
  scrollToAsked(tab, body);
}

/** 답을 보낸 뒤 지금 창에 열린 기사님의 문의를 받아 둔 목록으로 다시 그린다. */
function redraw(tab: Tab): void {
  const open = openPanel(tab);
  const book = lastBook(tab);
  if (open && book?.month === tab.state.month) draw(tab, open.person, open.body, book);
}

/** 알림에서 온 문의가 다른 기사님 것이면 잊는다. */
function forgetOthersAsk({ state }: Tab, book: InquiryBook | undefined, workerKey: string): void {
  const asked = book?.list?.find(({ id }) => id === state.askId);
  if (asked && asked.worker_key !== workerKey) state.askId = null;
}

/** 내역 창을 그린 뒤 부른다. 받아 둔 문의를 바로 보이고, 오래됐으면 다시 받아 새로 그린다. */
export function drawInquiries(tab: Tab, person: Person, body: HTMLElement): void {
  const { month } = tab.state;
  const { worker_key: workerKey } = person;
  const last = lastBook(tab);
  forgetOthersAsk(tab, last, workerKey);
  const book = last?.month === month && last.list ? last : null;
  if (book) draw(tab, person, body, book);
  if (book && isFresh(book)) return;
  refreshInquiries(tab, month).then((received) => {
    const open = openPanel(tab);
    if (open?.person.worker_key !== workerKey) return;
    forgetOthersAsk(tab, received, workerKey);
    draw(tab, open.person, open.body, received);
  }).catch(() => undefined); // 문의를 못 받아도 내역 창은 그대로 쓴다.
}
