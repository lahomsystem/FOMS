/** 승인 대기의 수 — 숫자 띠 · 위 줄 · 왼쪽 길잡이. */

import { setCount as setShellCount } from '../shell/frame';
import { allCards, type Page } from './page';
import type { InboxCard } from './types';
import { counts, LATER, stripTotals } from './view';

function setText(sel: string, text: number): void {
  const node = document.querySelector(sel);
  if (node) node.textContent = String(text);
}

/** 숫자 띠 · 위 줄 수 — AI 할 일 제안 수는 그 화면 조각이 알려 준 뒤에만 보인다. */
export function refreshCounts(page: Page): void {
  const totals = stripTotals(allCards(page), page.counts.actions);
  const today = page.counts.knowledge + totals.actions;
  setText('[data-ds-inbox-stat="today"]', today);
  setText('[data-ds-inbox-stat="knowledge"]', page.counts.knowledge);
  setText('[data-ds-inbox-stat="actions"]', totals.actions);
  // 카드를 읽은 뒤에만
  if (page.data || !page.c.urls.inbox) setText('[data-ds-inbox-stat="minutes"]', totals.minutes);
  const box = document.querySelector<HTMLElement>('[data-ds-inbox-stat-box="actions"]');
  if (box) box.hidden = !page.actionsKnown;
  if (page.actionsKnown || !page.shell.hasAttribute('data-badge-url')) setShellCount(today);
}

function paintNavCounts(n: Record<string, number>): void {
  Array.prototype.slice.call(document.querySelectorAll('[data-ds-inbox-bin-nav]')).forEach(function (item: Element) {
    const key = item.getAttribute('data-ds-inbox-bin-nav')!;
    const count = item.querySelector<HTMLElement>('[data-ds-inbox-bin-count]');
    if (count) { count.textContent = String(n[key] || 0); count.hidden = false; }
    item.classList.toggle('fb-nav-item--muted', !n[key]);
  });
}

/** 지금 보는 줄 표시. */
function markSelected(openBin: string): void {
  const selected = openBin ? document.querySelector('[data-ds-inbox-bin-nav="' + openBin + '"]')
    : document.querySelector('[data-ds-nav="inbox"]');
  const items = document.querySelectorAll('[data-ds-inbox-bin-nav], [data-ds-nav="inbox"]');
  Array.prototype.slice.call(items).forEach(function (item: Element) {
    item.classList.toggle('is-selected', item === selected);
    if (item === selected) item.setAttribute('aria-current', 'page'); else item.removeAttribute('aria-current');
  });
}

/** 왼쪽 길잡이 — 묶음 수(0 은 흐리게) · 나중에 볼 것 수 · 지금 보는 줄 표시. */
export function refreshNav(page: Page, all: InboxCard[]): void {
  const n = counts(all);
  n[LATER] = all.filter(function (card) { return page.deferred[card.id]; }).length + page.counts.snoozed;
  paintNavCounts(n);
  if (page.c.view !== 'inbox') return;
  markSelected(page.openBin);
}
