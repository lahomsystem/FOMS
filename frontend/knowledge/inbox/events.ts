/** 승인 대기 바탕이 받는 누름 · 키 · 폭 바뀜과 옆 창. */

import { clear } from '../shell/dom';
import * as review from '../shell/review-view';
import type { create } from './act';
import { load, render } from './draw';
import { allCards, findView, isPhone, status, type Page } from './page';
import { onClick as onPhoneClick } from './phone';
import { answer } from './question';
import { bulkScope } from './view';

type Act = ReturnType<typeof create> | null;

export function openAside(node: Node | null): Element | null {
  const aside = document.querySelector<HTMLElement>('[data-ds-inbox-aside]');
  if (!aside) return null;
  clear(aside);
  if (node) aside.appendChild(node);
  aside.hidden = false;
  return aside;
}

export function closeAside(): void {
  const aside = document.querySelector<HTMLElement>('[data-ds-inbox-aside]');
  if (!aside) return;
  aside.hidden = true;
  clear(aside);
}

/** 길잡이 · 묶음 열기 · 돌아가기 — 승인 대기 보기에서는 다시 읽지 않고 그 자리에서 바꾼다. */
function onNav(page: Page, target: Element, event: Event): boolean {
  const link = target.closest('[data-ds-inbox-bin-nav], [data-ds-nav="inbox"], [data-ds-bin-open], [data-ds-inbox-back]');
  if (!link || page.c.view !== 'inbox' || !page.data || isPhone(page)) return false;
  if (event && event.preventDefault) event.preventDefault();
  page.openBin = link.getAttribute('data-ds-inbox-bin-nav') || link.getAttribute('data-ds-bin-open') || '';
  render(page);
  return true;
}

function mine(node: Element): boolean {
  return !!node.closest('[data-ds-inbox-know], [data-ds-inbox-own], [data-ds-phone-pc-list]');
}

/** 표 승인 · 모두 승인 · 카드 단추 — 맡았으면 true. */
function onAct(page: Page, act: Act, target: Element): boolean {
  if (!act) return false;
  const tableApply = target.closest<HTMLButtonElement>('[data-ds-table-apply]');
  if (tableApply) { act.applyTable(tableApply); return true; }
  const bulk = target.closest<HTMLButtonElement>('[data-ds-inbox-bulk]');
  if (bulk) {
    act.bulk(bulk, bulkScope(allCards(page), page.openBin, page.c.wideBins, page.deferred, review));
    return true;
  }
  const button = target.closest<HTMLElement>('[data-ds-act]');
  if (button && mine(button)) { act.onAct(button); return true; }
  return false;
}

function onShellClick(page: Page, act: Act, event: Event): void {
  const target = event.target as Element | null;
  if (!target || !target.closest || onNav(page, target, event)) return;
  const pressed = target.closest('[data-ds-answer]');
  if (pressed && mine(pressed) && page.main) {
    answer(pressed, { urls: page.c.urls,
                      findView: function (id) { return findView(page, id); },
                      reload: function () { return load(page); },
                      done: function (text) { status(page, text); } });
    return;
  }
  if (onAct(page, act, target)) return;
  if (page.main && page.c.view === 'inbox') onPhoneClick(target);
}

/** 듣개를 건다. */
export function bindEvents(page: Page, act: Act): void {
  page.shell.addEventListener('click', function (event) { onShellClick(page, act, event); });
  page.phoneQuery.addEventListener('change', function () { if (page.data) render(page); });
  document.addEventListener('keydown', function (event) {
    const aside = document.querySelector<HTMLElement>('[data-ds-inbox-aside]');
    if (event.key === 'Escape' && aside && !aside.hidden) closeAside();
  });
}
