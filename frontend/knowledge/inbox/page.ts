/** 승인 대기 바탕의 상태 — 읽은 목록 · 연 묶음 · '나중에'로 접은 카드(이 탭에서만 기억하고 서버에는 쓰지 않는다). */

import { setStatus } from '../shell/dom';
import { PHONE_QUERY } from '../shell/frame';
import type { InboxCard, InboxChange, InboxCtx, InboxData } from './types';
import { fromQuery } from './view';

/** 화면에서 그려 넣는 자리. 카드 본문이 없는 보기에서는 비어 있다. */
export interface Parts {
  status: HTMLElement;
  bins: HTMLElement;
  open: HTMLElement;
  cards: HTMLElement;
  laterBox: HTMLElement;
  later: HTMLElement;
  laterTitle: HTMLElement;
  title: HTMLElement;
  count: HTMLElement;
  sub: HTMLElement;
  back: HTMLElement;
  bulk: HTMLButtonElement;
  bulkText: HTMLElement;
  ai: HTMLElement;
  erp: HTMLElement;
}

export interface Page {
  c: InboxCtx;
  root: HTMLElement;
  shell: Element;
  /** 카드 본문이 있는 보기 — 카드 · 표 · 폰 · 승인 부품은 여기서만 쓴다. */
  main: boolean;
  phoneQuery: MediaQueryList;
  parts: Parts;
  data: InboxData | null;
  counts: { knowledge: number; actions: number; snoozed: number };
  actionsKnown: boolean;
  openBin: string;
  /** 주소의 '나중에 볼 것' — 접은 AI 제안 수가 늦게 와도 연다. */
  startBin: string;
  laterKey: string;
  deferred: Record<string, boolean>;
}

function partsOf(root: Element): Parts {
  const q = function <T extends HTMLElement = HTMLElement>(sel: string): T { return root.querySelector<T>(sel)!; };
  return { status: q('[data-ds-inbox-status]'), bins: q('[data-ds-inbox-bins]'), open: q('[data-ds-inbox-open]'),
           cards: q('[data-ds-inbox-cards]'), laterBox: q('[data-ds-inbox-later-box]'), later: q('[data-ds-inbox-later]'),
           laterTitle: q('[data-ds-inbox-later-title]'), title: q('[data-ds-inbox-title]'),
           count: q('[data-ds-inbox-know-count]'), sub: q('[data-ds-inbox-sub]'), back: q('[data-ds-inbox-back]'),
           bulk: q<HTMLButtonElement>('[data-ds-inbox-bulk]'), bulkText: q('[data-ds-inbox-bulk-text]'),
           ai: q('[data-ds-inbox-ai]'), erp: q('[data-ds-inbox-erp]') };
}

function readDeferred(laterKey: string): Record<string, boolean> {
  const out: Record<string, boolean> = {};
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(laterKey) || '[]') as string[];
    saved.forEach(function (id) { out[id] = true; });
  } catch (e) {
    return {};  // 저장 막힘 = 이 화면에서만 기억
  }
  return out;
}

export function saveDeferred(page: Page): void {
  try {
    window.sessionStorage.setItem(page.laterKey, JSON.stringify(Object.keys(page.deferred)));
  } catch (e) {
    return;  // 저장 막힘 — 이 화면에서는 그대로 접혀 있다
  }
}

/** 처음 상태 — 수는 서버가 센 것으로 시작하고, 연 묶음은 주소에서 읽는다. */
export function pageOf(c: InboxCtx, root: HTMLElement): Page {
  const shell = root.closest('[data-ds-shell]') || document.body;
  const openBin = c.view === 'inbox' && window.location ? fromQuery(window.location.search) : '';
  const laterKey = 'foms-ds-inbox-later:' + (shell.getAttribute('data-ds-uid') || 'anon');
  return {
    c: c, root: root, shell: shell,
    main: !!root.querySelector('[data-ds-inbox-status]'),
    phoneQuery: window.matchMedia(PHONE_QUERY),
    parts: partsOf(root),
    data: null,
    counts: { knowledge: Number(root.getAttribute('data-knowledge-count')) || 0, actions: 0, snoozed: 0 },
    actionsKnown: false,
    openBin: openBin,
    startBin: openBin,
    laterKey: laterKey,
    deferred: readDeferred(laterKey),
  };
}

export function isPhone(page: Page): boolean {
  return page.phoneQuery.matches;
}

export function allCards(page: Page): InboxCard[] {
  return (page.data && page.data.cards) || [];
}

export function findView(page: Page, changeId: number | string): InboxChange | null {
  const id = Number(changeId);
  const cards = allCards(page);
  for (let i = 0; i < cards.length; i += 1) {
    const views = [cards[i]!.main].concat(cards[i]!.attached!);
    for (let j = 0; j < views.length; j += 1) if (views[j]!.id === id) return views[j]!;
  }
  return null;
}

export function status(page: Page, text: string, kind?: string): void {
  setStatus(page.parts.status, text, kind);
}
