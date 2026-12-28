/** 정산 화면을 켠다. 이 스크립트는 화면이 열릴 때마다 처음부터 다시 돈다. */

import { startScreen } from '../shell/start';
import { getReply, reasonOrStatus, withQuery } from './lib/api';
import type { Envelope } from './lib/api';
import { closestTo } from './lib/dom';
import { setUpOps } from './ops/main';
import { setUpProducts } from './products/tab';
import { leaveFocusOnEscape, setUpFocusMode } from './shell/focus-mode';
import { setUpFontScale } from './shell/font-scale';
import { initialPeriod, setUpPeriod } from './shell/period';
import type { Period } from './shell/period';
import { activeTab, DEFAULT_TAB, openTab, setUpTabs } from './shell/tabs';
import { setUpUrlState } from './shell/url-state';
import { showState } from './shell/view-state';
import type { ViewState } from './shell/view-state';
import type { Aggregates, Screen } from './summary/model';
import { renderAll } from './summary/render';
import { createTooltip } from './summary/tooltip';
import type { Tooltip } from './summary/tooltip';
import { renderTrend, SUMMARY_TREND } from './summary/trend';

const OFFLINE = '집계 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.';
const RESIZE_WAIT_MS = 150;

// 스크립트가 도는 동안에만 읽을 수 있는 값이라 맨 먼저 잡아 둔다.
const ownScript = document.currentScript;

function refusalText(response: Response, body: Envelope<unknown> | null): string {
  return reasonOrStatus(body?.error, response);
}

/** 집계를 받아 요약 · 분석 탭에 그리는 일을 맡는다. */
class SummaryBoard {
  private data: Aggregates | null = null;
  private lastRequest = 0;

  constructor(
    private readonly root: HTMLElement, private readonly period: Period, private readonly tip: Tooltip,
  ) {}

  /** 받아 둔 집계가 있으면 다시 그린다. */
  readonly redraw = (): void => {
    if (this.data) renderAll(this.screenOf(this.data));
  };

  readonly redrawTrend = (): void => {
    if (this.data) renderTrend(this.screenOf(this.data), SUMMARY_TREND);
  };

  readonly load = async (): Promise<void> => {
    this.lastRequest += 1;
    const request = this.lastRequest;
    this.show('loading');
    const reply = await getReply<Aggregates>(this.url(), refusalText, OFFLINE);
    if (request !== this.lastRequest) return; // 늦게 온 답이 새 화면을 덮지 않게 버린다.
    if (!reply.ok) {
      this.show(reply.status === 403 ? 'denied' : 'error', reply.message);
      return;
    }
    this.data = reply.data;
    this.show('ready');
    try {
      this.redraw();
    } catch {
      this.show('error', OFFLINE);
    }
  };

  private screenOf(data: Aggregates): Screen {
    return { root: this.root, data, period: this.period, tip: this.tip };
  }

  private show(state: ViewState, detail = ''): void {
    showState(this.root, state, state === 'error' ? detail : '');
    if (state !== 'ready') this.tip.hide();
    // 권한이 없으면 탭 줄이 사라지므로, 안내 글이 있는 요약 탭으로 돌려놓는다.
    if (state === 'denied' && activeTab(this.root) !== DEFAULT_TAB) {
      openTab(this.root, DEFAULT_TAB);
      this.redraw();
    }
  }

  private url(): string {
    const base = this.root.getAttribute('data-aggregates-url') || '/api/settlement/aggregates';
    const { granularity, from, to } = this.period;
    return withQuery(base, { granularity, date_from: from, date_to: to });
  }
}

/** 창과 문서에 다는 이벤트. 화면이 다른 화면으로 바뀌면 모두 떼어, 다시 들어왔을 때 겹치지 않게 한다. */
function listenWhileOnScreen(root: HTMLElement, onResize: () => void): void {
  let timer = 0;
  const resized = (): void => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => {
      if (root.isConnected) onResize();
    }, RESIZE_WAIT_MS);
  };
  const swapped = (): void => {
    if (root.isConnected) return;
    window.removeEventListener('resize', resized);
    document.removeEventListener('keydown', leaveFocusOnEscape);
    document.removeEventListener('foms:main-content-swapped', swapped);
  };
  window.addEventListener('resize', resized);
  document.addEventListener('keydown', leaveFocusOnEscape);
  document.addEventListener('foms:main-content-swapped', swapped);
}

function start(root: HTMLElement): void {
  const period = initialPeriod();
  const board = new SummaryBoard(root, period, createTooltip(root));
  setUpPeriod(root, period, { onReload: () => void board.load(), onRedraw: board.redrawTrend });
  openTab(root, DEFAULT_TAB);
  setUpTabs(root, board.redraw);
  root.addEventListener('click', (event) => {
    if (closestTo(event, '[data-settlement-retry]')) void board.load();
  });
  setUpFocusMode(root);
  setUpFontScale(root);
  listenWhileOnScreen(root, board.redraw);
  void board.load();
  setUpOps(root);
  setUpProducts(root);
  setUpUrlState(root, ownScript);
}

startScreen('[data-foms-settlement-dashboard]', '__FOMS_SETTLEMENT_DASHBOARD_BOUND', start);
