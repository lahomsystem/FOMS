/**
 * 승인 대기 바탕 그리기.
 *
 * PC: 첫 화면은 묶음마다 한 줄(제목 · 수 · 설명 · 첫 장 · 어림 · 열기) + 빈 묶음 한 줄 + 간단한 제안 모두 승인. 묶음을 열면 그
 * 묶음 카드만(표 묶음은 표 한 장 · 정할 묶음은 질문 카드) 보이고 연 묶음은 주소(?tab=inbox&bin=)에 남는다.
 * 폰(640px 아래): phone.ts 가 그린다.
 */

import { clear, el, getJson } from '../shell/dom';
import { icon } from '../shell/icon';
import * as review from '../shell/review-view';
import { laterTitle, syncUnsure } from './ask';
import { build as buildCard } from './card';
import { refreshCounts, refreshNav } from './counts';
import { merge } from './group';
import { button } from './kit';
import { allCards, isPhone, saveDeferred, status, type Page } from './page';
import { render as renderPhone } from './phone';
import { build as buildQuestion } from './question';
import { render as renderTable } from './table';
import type { InboxCard, InboxData } from './types';
import { addressFor, binOf, binRows, bulkScope, emptyLine, find, inBin, LATER, phoneSplit, setEst,
         type BinRow } from './view';

function binRow(row: BinRow): HTMLLIElement {
  const head = el('span', { cls: 'f-row f-gap4', children: [el('span', { cls: 'f-strong', text: row.title }),
                                                             el('span', { cls: 'f-count', text: row.n })] });
  const peek = el('span', { cls: 'f-row-nw f-small', children: [icon('document', 'f-i-muted'),
                                                               el('span', { cls: 'f-ellipsis', text: row.peek })] });
  const open = button('열기', null, 'f-btn-small f-btn-primary');
  open.setAttribute('data-ds-bin-open', row.key);
  return el('li', { cls: 'fb-bin', attrs: { 'data-bin': row.key }, children: [
    el('div', { cls: 'f-col f-gap4 fb-bin__text',
                children: [head, el('span', { cls: 'f-small f-muted', text: row.line }), peek] }),
    el('div', { cls: 'f-row',
                children: [el('span', { cls: 'f-small f-muted f-num', text: '예상 ' + row.mins + '분' }), open] })] });
}

/** 첫 화면 — 묶음 줄 + 빈 묶음 한 줄(카드가 0 이면 안내 한 줄만). */
function renderOverview(page: Page, all: InboxCard[]): void {
  const bins = page.parts.bins;
  clear(bins);
  if (!all.length) {
    // 이 칸 것만 말한다
    bins.appendChild(el('li', { cls: 'f-empty fb-bin-empty', text: '승인할 지식 수정 제안이 없습니다.' }));
    return;
  }
  binRows(all, page.c.display).forEach(function (row) { bins.appendChild(binRow(row)); });
  const none = emptyLine(all);
  if (none) bins.appendChild(el('li', { cls: 'f-small f-muted fb-bin fb-bin--none', text: none }));
}

/** 카드 한 장을 놓는다 — 접은 카드면 true. */
function placeCard(page: Page, card: InboxCard, later: boolean): boolean {
  const node = binOf(card) === 'decide' ? buildQuestion(card) : buildCard(card, page.c);
  if (later || page.deferred[card.id]) {  // 이미 접은 카드에는 '나중에'가 할 일이 없다
    Array.prototype.slice.call(node.querySelectorAll('[data-ds-act="later"]'))
      .forEach(function (b: HTMLElement) { b.hidden = true; });
  }
  if (!later && page.deferred[card.id]) { page.parts.later.appendChild(node); return true; }
  page.parts.cards.appendChild(node);
  return false;
}

/** 연 묶음(또는 나중에 볼 것)의 카드 — 표 묶음은 PC 에서 표 한 장, 정할 묶음은 질문 카드. */
function renderOpen(page: Page, all: InboxCard[]): void {
  const parts = page.parts;
  clear(parts.cards);
  clear(parts.later);
  const later = page.openBin === LATER;
  const cards = later ? all.filter(function (card) { return page.deferred[card.id]; }) : inBin(all, page.openBin);
  if (page.c.wideBins.indexOf(page.openBin) >= 0 && page.main) {
    renderTable(parts.cards, cards, page.openBin, page.deferred, parts.later);
    parts.laterBox.hidden = !parts.later.firstChild;
    parts.laterTitle.textContent = '보류한 항목 ' + parts.later.children.length + '건';
    return;
  }
  let folded = 0;
  cards.forEach(function (card) { if (placeCard(page, card, later)) folded += 1; });
  parts.laterBox.hidden = !folded;
  parts.laterTitle.textContent = page.main ? laterTitle(cards, page.deferred) : '보류한 항목 ' + folded + '건';
}

/** 없거나 빈 묶음이면 목록으로 돌아간다. */
function dropEmptyBin(page: Page, all: InboxCard[]): void {
  if (!page.openBin) return;
  const filled = page.openBin === LATER
    ? page.counts.snoozed || all.some(function (card) { return page.deferred[card.id]; })
    : inBin(all, page.openBin).length;
  if (!filled) page.openBin = '';
}

/** 연 묶음이 바뀌면 다른 조각에 알린다. */
function announceBin(page: Page): void {
  if (page.root.getAttribute('data-ds-inbox-bin') === page.openBin) return;
  page.root.setAttribute('data-ds-inbox-bin', page.openBin);
  page.root.dispatchEvent(new CustomEvent('ds:inbox-bin', { bubbles: true }));
}

function renderHead(page: Page, all: InboxCard[]): void {
  const parts = page.parts;
  const openBin = page.openBin;
  const bin = find(openBin);
  parts.title.textContent = openBin ? (bin ? bin.title : '보류한 항목') : '지식 수정';
  parts.count.textContent = String(openBin ? (openBin === LATER
    ? all.filter(function (x) { return page.deferred[x.id]; }).length
    : inBin(all, openBin).length) : all.length);
  parts.sub.hidden = parts.bins.hidden = !!openBin;
  parts.back.hidden = parts.open.hidden = !openBin;
}

/** 모두 승인 단추와 AI 제안 안내. */
function renderFoot(page: Page, all: InboxCard[]): void {
  const parts = page.parts;
  const ids = bulkScope(all, page.openBin, page.c.wideBins, page.deferred, review);
  parts.bulk.hidden = ids.length < 2;
  parts.bulkText.textContent = '간단한 제안 ' + ids.length + '건 모두 승인';
  const waiting = (page.data && page.data.counts && page.data.counts.ai_waiting) || 0;
  parts.ai.hidden = !waiting;  // AI 제안 주 상한 — 자리를 기다리는 AI 제안이 있을 때만
  parts.ai.textContent = waiting ? review.aiLine(page.data) : '';
}

function renderPc(page: Page, all: InboxCard[]): void {
  dropEmptyBin(page, all);
  const openBin = page.openBin;
  // 묶음을 열면 그 묶음 카드만(나중에 볼 것은 접은 AI 제안도)
  if (page.parts.erp) page.parts.erp.hidden = !!openBin && openBin !== LATER;
  announceBin(page);
  renderHead(page, all);
  if (openBin) renderOpen(page, all); else renderOverview(page, all);
  renderFoot(page, all);
  window.history.replaceState(null, '', addressFor(page.c.urls.page, openBin, window.location.search));
}

export function render(page: Page): void {
  const all = allCards(page);
  if (page.data) page.counts.knowledge = all.length;
  refreshNav(page, all);
  refreshCounts(page);
  if (page.c.view !== 'inbox' || !page.parts.bins) return;
  page.root.classList.toggle('is-phone', isPhone(page));
  if (!isPhone(page)) renderPc(page, all);
  else if (page.main) renderPhone(phoneSplit(all, page.deferred, review), page.c);
}

export async function load(page: Page): Promise<void> {
  if (page.c.view === 'inbox') status(page, '불러오는 중…');
  const res = await getJson<InboxData>(page.c.urls.inbox);
  if (!res.ok) {
    status(page, res.error, 'error');
    return;
  }
  page.data = res.data;
  if (page.main) {
    merge(page.data);
    syncUnsure(allCards(page), page.deferred);
  }
  setEst(page.data && page.data.est_secs);  // 묶음 어림 초 — 잰 값이 쌓인 묶음만
  status(page, '');
  render(page);
}

export function defer(page: Page, cardId: number | string): void {
  page.deferred[cardId] = true;
  saveDeferred(page);
  render(page);
}

export function setCount(page: Page, kind: 'knowledge' | 'actions' | 'snoozed', n: number): void {
  if (kind !== 'knowledge' && kind !== 'actions' && kind !== 'snoozed') return;  // snoozed = 접은 AI 제안
  page.counts[kind] = Math.max(0, Math.floor(Number(n) || 0));
  const openLater = page.counts.snoozed && page.startBin === LATER && page.data && !page.openBin;
  if (kind === 'snoozed' && openLater) page.openBin = LATER;
  if (kind === 'snoozed') { page.startBin = ''; if (page.data) render(page); else refreshNav(page, allCards(page)); }
  if (kind === 'actions') page.actionsKnown = true;
  refreshCounts(page);
}
