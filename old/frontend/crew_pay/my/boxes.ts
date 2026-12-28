/** 문의를 보낸 뒤 그 자리에 세우는 '문의함' 상자. */

/** 서버가 돌려준 문의 한 건에서 상자에 적는 것. */
export interface Inquiry {
  id?: number;
  message?: string;
  created_at?: string;
}

function make(tag: string, className: string, text = ''): HTMLElement {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

function icon(className: string): HTMLElement {
  const node = make('i', className);
  node.setAttribute('aria-hidden', 'true');
  return node;
}

function twoDigits(value: number): string {
  return String(value).padStart(2, '0');
}

/** "연-월-일 시:분" 을 오늘이면 "오늘 시:분", 아니면 "월/일 시:분" 으로 적는다. */
function stampText(stamp: string | undefined): string {
  const text = String(stamp || '');
  if (text.length < 16) return text;
  const now = new Date();
  const today = `${now.getFullYear()}-${twoDigits(now.getMonth() + 1)}-${twoDigits(now.getDate())}`;
  if (text.slice(0, 10) === today) return `오늘 ${text.slice(11, 16)}`;
  return `${parseInt(text.slice(5, 7), 10)}/${parseInt(text.slice(8, 10), 10)} ${text.slice(11, 16)}`;
}

/** 말풍선 그림과 글을 담은 상자 한 줄. */
function askedLine(badgeText: string, rest = ''): HTMLElement {
  const line = make('div', 'foms-ip__rq');
  const badge = make('span', 'foms-ip__badge is-check');
  badge.append(icon('far fa-comment-dots'), document.createTextNode(badgeText));
  line.append(badge);
  if (rest) line.append(document.createTextNode(rest));
  return line;
}

/** 날짜 줄과 달 전체가 같은 모양을 쓴다. */
function buildReply(inquiry: Inquiry | null, reasonText: string): HTMLElement {
  const reply = make('div', 'foms-ip__reply');
  const when = stampText(inquiry?.created_at);
  const message = inquiry?.message ? ` — "${inquiry.message}"` : '';
  reply.append(askedLine(`문의함${when ? ` · ${when}` : ''}`, ` ${reasonText}${message}`));
  return reply;
}

/** 달 전체 문의의 목록 칸에 상자를 맨 위로 더하고 칸을 보인다. */
function addToMonthList(root: HTMLElement, list: HTMLElement, inquiry: Inquiry | null, reasonText: string): void {
  const line = make('div', 'foms-ip__ln');
  if (inquiry?.id) line.setAttribute('data-inq-id', String(inquiry.id));
  line.append(buildReply(inquiry, reasonText));
  list.insertBefore(line, list.firstChild);
  list.classList.add('foms-ip__card');
  list.hidden = false;
  const head = root.querySelector<HTMLElement>('[data-ip-month-head]');
  if (head) head.hidden = false;
}

/** 달 전체 문의를 보낸 뒤에는 목록 칸에 상자를 더하고, 단추 자리는 '답을 기다립니다' 표시로 바꾼다. */
function markMonthAsked(root: HTMLElement, button: HTMLElement, inquiry: Inquiry | null, reasonText: string): void {
  const list = root.querySelector<HTMLElement>('[data-ip-month-asks]');
  if (list) addToMonthList(root, list, inquiry, reasonText);
  const wait = make('div', 'foms-ip__reply');
  wait.setAttribute('data-ip-month-wait', '');
  wait.append(askedLine('문의함 · 답을 기다립니다'));
  button.replaceWith(wait);
  if (list && !list.hidden) list.scrollIntoView({ block: 'nearest' });
}

/** 보낸 줄의 단추 자리에 '문의함' 상자를 둔다. 답을 받은 뒤의 '다시 문의하기' 도 같아서 앞 상자 뒤에 새 상자가 선다. */
export function markAsked(root: HTMLElement, button: HTMLElement, inquiry: Inquiry | null, reasonText: string): void {
  if (button.hasAttribute('data-ip-month')) markMonthAsked(root, button, inquiry, reasonText);
  else if (button.classList.contains('foms-ip__ask')) button.replaceWith(buildReply(inquiry, reasonText));
}
