/**
 * 승인 대기 화면 바탕([data-ds-inbox]).
 *
 * - 읽기 GET /api/brain/inbox 한 번 → 왼쪽 길잡이 수(묶음들 · 나중에 볼 것 — 0 은 흐리게) · 숫자 띠 · 묶음 줄 · 카드.
 *   다시 확인 · 판 보기에서도 길잡이 수를 채운다(지식 칸을 여는 사람만 — data-inbox-url 이 있을 때).
 * - AI 할 일 제안 조각(erp.ts · erp-nav.ts)에는 수 · 옆 창 · 폰 여부를 내주고, 준비되면 뿌리에 'ds:inbox-ready' 를
 *   낸다(늦게 시작한 쪽은 data-ds-inbox-ready="1" 을 본다).
 *
 * 글은 textContent 만 · 요청은 shell/dom.ts 한 곳.
 */

import { startRequestList } from '../request/list';
import { create } from './act';
import { startClock } from './clock';
import { defer, load, setCount } from './draw';
import { refreshCounts } from './counts';
import { startErp } from './erp';
import { startErpNav } from './erp-nav';
import type { ErpHost } from './erp-types';
import { bindEvents, closeAside, openAside } from './events';
import { startGroup } from './group';
import { ctx } from './kit';
import { startLearned } from './learned';
import { findView, isPhone, pageOf, status, type Page } from './page';
import { watch } from './phone';
import { startRecheck } from './recheck';
import { startReleases } from './releases';
import { startUndo } from './undo';

/** 본문 말고 다른 보기 — 자리가 없으면 저마다 아무 일도 하지 않는다. */
function startViews(root: HTMLElement): void {
  startRecheck(root);
  startReleases(root);
  startLearned(root);
  const requests = document.querySelector<HTMLElement>('[data-ds-reqs]');
  if (requests) startRequestList(requests);
}

/** 카드 본문의 부품 — 켜는 차례는 시계 · 묶음 · 되돌리기 · 승인. */
function startCards(page: Page): ReturnType<typeof create> | null {
  if (!page.main) return null;
  const reload = function (): Promise<void> { return load(page); };
  startClock();
  startGroup(reload);
  startUndo(reload);
  return create({ urls: page.c.urls, root: page.root, reload: reload,
                  findView: function (id) { return findView(page, id); },
                  defer: function (id) { defer(page, id); },
                  status: function (text, kind) { status(page, text, kind); } });
}

function erpHost(page: Page): ErpHost {
  return {
    isPhone: function () { return isPhone(page); },
    setCount: function (kind, n) { setCount(page, kind, n); },
    openAside: function (node) { openAside(node); },
    closeAside: closeAside,
  };
}

function start(): void {
  const c = ctx();
  if (!c) return;
  const root = c.root as HTMLElement;
  startViews(root);
  const page = pageOf(c, root);
  bindEvents(page, startCards(page));
  const host = erpHost(page);
  startErp(root, host);
  startErpNav(root, host);
  if (page.main) watch();
  if (c.urls.inbox) load(page); else refreshCounts(page);
  root.setAttribute('data-ds-inbox-ready', '1');
  root.dispatchEvent(new CustomEvent('ds:inbox-ready', { bubbles: true, detail: { view: c.view } }));
}

start();
