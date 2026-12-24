/** 손잡이와 서랍 틀. 모양은 도면팀 서랍(dwrd) 것을 그대로 쓴다. */
import { html, NOTHING, type Html } from '../../shell/html';
import type { Board } from '../lib/board';
import type { Counts } from '../lib/types';
import { staleLine } from '../lib/parts';
import { scheduleBody } from './schedule';
import { todoBody } from './todo';

export type Tab = 'todo' | 'sched';

export interface View {
  isOpen: boolean;
  tab: Tab;
  /** 접어 두는 줄 가운데 펼친 것. */
  opened: Set<string>;
}

function handle(isOpen: boolean, counts: Counts | null): Html {
  return html`<button type="button" class="dwrd-tab ${isOpen ? 'is-open' : ''}" data-mytask-desk="handle" aria-expanded="${String(isOpen)}">
    <span class="dwrd-tab-ic" aria-hidden="true">✅</span>
    <span class="dwrd-tab-vt">내 할 일</span>
    ${counts ? html`<span class="dwrd-tab-cnt">${counts.todo}</span>` : NOTHING}
    ${counts?.late ? html`<span class="dwrd-tab-urg">늦음<br>${counts.late}</span>` : NOTHING}
  </button>`;
}

function chip(tab: Tab, shown: Tab, text: string, number: Html): Html {
  return html`<button type="button" class="dwrd-chip" data-mytask-desk="${tab}" aria-pressed="${String(tab === shown)}">
    ${text}${number}
  </button>`;
}

function body({ tab, opened }: View, { status, data }: Board): Html {
  const retry = html`<button type="button" class="dwrd-ab dwrd-ab--open" data-mytask-desk="retry">다시 불러오기</button>`;
  if (data) return html`${status === 'failed' ? staleLine(retry) : NOTHING}${tab === 'todo' ? todoBody(data, opened) : scheduleBody(data, opened)}`;
  if (status !== 'failed') return html`<div class="dwrd-empty">불러오는 중입니다.</div>`;
  return html`<div class="dwrd-empty">
    <p>목록을 불러오지 못했습니다.</p>
    ${retry}
  </div>`;
}

function panel(view: View, board: Board): Html {
  const { counts } = board;
  return html`<aside class="dwrd-drawer" aria-label="내 할 일">
    <div class="dwrd-head">
      <div class="dwrd-title">
        <h2>내 할 일</h2>
        <span class="dwrd-sum">내 담당 주문만</span>
        <button type="button" class="dwrd-x" data-mytask-desk="close" aria-label="닫기">✕</button>
      </div>
      <div class="dwrd-chips">
        ${chip('todo', view.tab, '할 일', counts ? html`<i>${counts.todo}</i>` : NOTHING)}
        ${chip('sched', view.tab, '내 일정', counts?.risky ? html`<i class="mytask-risky">${counts.risky}</i>` : NOTHING)}
      </div>
    </div>
    <div class="dwrd-body" tabindex="-1">${body(view, board)}</div>
    <div class="dwrd-foot">
      <span>처리하면 목록에서 빠집니다.</span>
      <a href="#" data-mytask-desk="alerts">알림 전체 보기 →</a>
    </div>
  </aside>`;
}

export function deskHtml(view: View, board: Board): Html {
  return html`${handle(view.isOpen, board.counts)}${view.isOpen ? panel(view, board) : NOTHING}`;
}
