/**
 * 저장한 뒤 오른쪽 아래에 뜨는 검수 메모 카드. 메모마다 [보기]와 [끄기]가 있고 시트는 바꾸지 않는다.
 * 카드는 문서의 `body` 에 붙고, 다시 띄울 때도 같은 것을 쓴다.
 */
import { el } from '../el';
import type { ReviewMemo } from './memo';

/** 시트 하나의 메모들. */
export interface ReviewGroup { sheetId: string; sheetName?: string; memos: ReviewMemo[] }
export interface ReviewHandlers {
  look?(sheetId: string, memo: ReviewMemo): void;
  off?(sheetId: string, memo: ReviewMemo): void;
}

let card: HTMLElement | null = null;
let list!: HTMLElement;
let sub!: HTMLElement;
let on: ReviewHandlers = {};
let groups: ReviewGroup[] = [];

function button(text: string, cls: string, title?: string): HTMLButtonElement {
  const b = el('button', 'dws-btn ' + cls, text);
  b.type = 'button';
  if (title) { b.title = title; }
  return b;
}

function live(): ReviewGroup[] { return groups.filter(function (g) { return g.memos.length > 0; }); }

export function count(): number { return live().reduce(function (n, g) { return n + g.memos.length; }, 0); }

/** [보기]로 보여 줄 것이 있는 메모만 단추를 단다. */
function canLook(m: ReviewMemo): boolean { return (m.ids && m.ids.length > 0) || !!m.field || m.rule === 'bom'; }

function build(): HTMLElement {
  const card = el('section', 'dws-review-card');
  card.setAttribute('role', 'region');
  card.setAttribute('aria-label', 'AI 도면팀원 검수 메모');
  card.hidden = true;
  const head = el('div', 'dws-review-head');
  head.appendChild(el('span', 'dws-review-avatar', 'AI'));
  const title = el('div', 'dws-review-title');
  title.appendChild(el('strong', 'dws-review-name', 'AI 도면팀원'));
  sub = el('span', 'dws-review-sub');
  sub.setAttribute('aria-live', 'polite');
  title.appendChild(sub);
  head.appendChild(title);
  const close = el('button', 'dws-review-close', '×');
  close.type = 'button';
  close.setAttribute('aria-label', '검수 메모 닫기');
  close.addEventListener('click', hide);
  head.appendChild(close);
  card.appendChild(head);
  list = el('ul', 'dws-review-list');
  card.appendChild(list);
  card.appendChild(el('p', 'dws-review-foot', '메모는 시트를 바꾸지 않아요. 맞지 않는 메모는 [끄기]를 눌러 주세요.'));
  card.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); hide(); } });
  return document.body.appendChild(card);
}

function item(g: ReviewGroup, m: ReviewMemo): HTMLElement {
  const li = el('li', 'dws-review-item');
  li.appendChild(el('span', 'dws-review-text', m.text));
  const acts = el('span', 'dws-review-acts');
  if (canLook(m)) {
    const look = button('보기', 'dws-review-look');
    look.addEventListener('click', function () { if (on.look) { on.look(g.sheetId, m); } });
    acts.appendChild(look);
  }
  const off = button('끄기', 'dws-review-off', '이 시트에서 이 메모를 다시 띄우지 않아요');
  off.addEventListener('click', function () {
    g.memos = g.memos.filter(function (x) { return x !== m; });
    if (on.off) { on.off(g.sheetId, m); }
    if (count()) { render(); } else { hide(); }
  });
  acts.appendChild(off);
  li.appendChild(acts);
  return li;
}

function render(): void {
  const shown = live(), many = shown.length > 1;
  while (list.firstChild) { list.removeChild(list.firstChild); }
  sub.textContent = '검수 메모 ' + count() + '개' + (many ? '' : ' · ' + (shown[0]?.sheetName || '도면'));
  shown.forEach(function (g) {
    if (many) { list.appendChild(el('li', 'dws-review-sheet', g.sheetName || '도면')); }
    g.memos.forEach(function (m) { list.appendChild(item(g, m)); });
  });
}

/** 메모를 띄운다. 메모가 하나도 없으면 카드를 숨긴다. */
export function show(next: ReviewGroup[] | null, handlers?: ReviewHandlers): void {
  groups = (next || []).map(function (g) { return { sheetId: g.sheetId, sheetName: g.sheetName, memos: (g.memos || []).slice() }; });
  on = handlers || {};
  if (!count()) { hide(); return; }
  if (!card) { card = build(); }
  render();
  card.hidden = false;
}

export function hide(): void {
  groups = [];
  if (card) { card.hidden = true; }
}

export function isOpen(): boolean { return !!card && !card.hidden; }
