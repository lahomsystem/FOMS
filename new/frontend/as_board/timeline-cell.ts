/** 기록을 바꾸면 표의 내용 칸 글도 함께 바꾼다. */
import { highlightTimelineStatic } from './highlight';
import { findOneInOrderScopes } from './orders';

interface SummaryChange {
  /** 최근 기록 줄인지, 처음 접수 줄인지. */
  line: 'recent' | 'anchor';
  countDelta: number;
}

/** 서버가 칸에 적는 것과 같은 글이 되도록, 줄이 갈리는 자리를 빈칸으로 바꾼 뒤 한 줄로 접는다. */
function plainText(body: Element | null): string {
  if (!body) return '';
  body.querySelectorAll('div, p, li, br').forEach((element) => element.after(' '));
  return (body.textContent ?? '').replace(/\s+/g, ' ').trim();
}

function summaryLine(cell: HTMLElement, isAnchor: boolean): HTMLElement {
  const name = isAnchor ? 'as-tl-cell__anchor' : 'as-tl-cell__recent';
  const found = cell.querySelector<HTMLElement>('.' + name);
  if (found) return found;
  const line = document.createElement('div');
  line.className = name + ' text-truncate';
  const anchor = isAnchor ? null : cell.querySelector('.as-tl-cell__anchor');
  if (anchor) anchor.after(line);
  else cell.prepend(line);
  return line;
}

/** 기록이 하나도 없던 칸의 단추는 첫 기록과 함께 펼치는 단추로 바뀐다. */
function addToCount(cell: HTMLElement, delta: number): void {
  const badge = cell.querySelector('.as-tl-cell__expand, .as-tl-cell__empty');
  if (!badge) return;
  const before = badge.classList.contains('as-tl-cell__expand')
    ? parseInt((badge.textContent ?? '').replace(/[^0-9]/g, ''), 10) || 0
    : 0;
  badge.className = 'as-tl-cell__expand';
  badge.textContent = '타임라인 ' + (before + delta);
}

/** 저장한 기록 한 줄로 내용 칸을 바로 고친다. 휴대폰 카드에는 이 칸이 없다. */
export function updateAsCellSummary(orderId: string, html: string, change: SummaryChange): void {
  const cell = findOneInOrderScopes(orderId, '.as-tl-cell');
  if (!cell) return;
  const parsed = document.createElement('div');
  parsed.innerHTML = html;
  const text = plainText(parsed.querySelector('.as-tl-item__body'));
  const isAnchor = change.line === 'anchor';
  const line = summaryLine(cell, isAnchor);
  line.textContent = '';
  const chip = isAnchor ? null : parsed.querySelector('.as-tl-chip, .as-tl-item__sysicon');
  if (chip) line.append(chip, ' ');
  line.append(text);
  // 글이 바뀌었으니 찾는 말 칠하기를 다시 할 수 있게 표시를 지운다.
  delete line.dataset.highlightApplied;
  highlightTimelineStatic(cell);
  if (change.countDelta) addToCount(cell, change.countDelta);
}

/** 지운 뒤에는 무엇이 새 최근 기록인지 화면이 알 수 없어, 서버가 다시 그린 칸으로 통째로 바꾼다. */
export function replaceAsCellSummary(orderId: string, html: string | undefined): void {
  const cell = findOneInOrderScopes(orderId, '.as-tl-cell');
  if (!cell || !html) return;
  cell.outerHTML = html;
  const fresh = findOneInOrderScopes(orderId, '.as-tl-cell');
  if (fresh) highlightTimelineStatic(fresh);
}
