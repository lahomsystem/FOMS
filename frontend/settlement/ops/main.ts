/** 정산 화면 '실무' 탭을 켠다. 탭을 처음 열 때 목록을 받고, 필터 · 쪽 · 저장 단추를 잇는다. */

import { closestTo, find } from '../lib/dom';
import { closeIssueForm, confirmBalance, openIssueForm, submitIssue } from './actions';
import { fetchRows, Refused, rowsUrl } from './api';
import { exportCsv } from './csv';
import type { Board, Filters, RowsData } from './model';
import { renderAging, renderBucketChip, renderFoot, renderKpis, renderPager } from './summary';
import { renderRows } from './table';
import { clearNotice, showState, syncChips } from './view';

const OPS_TAB = 'ops';
const UNREACHABLE = '정산 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.';

class OpsBoard implements Board {
  readonly filters: Filters = { period: 'all', settlement: 'all', channel: 'all', bucket: '', page: 1 };
  readonly showChannelColumn: boolean;
  data: RowsData | null = null;
  busy = false;
  issueOrderId: string | null = null;
  private lastRequest = 0;

  constructor(readonly root: HTMLElement) {
    this.showChannelColumn = root.hasAttribute('data-settlement-ops-channel-col');
  }

  async load(): Promise<void> {
    this.lastRequest += 1;
    const request = this.lastRequest;
    showState(this.root, 'loading');
    try {
      const data = await fetchRows(rowsUrl(this.root, this.filters));
      if (request !== this.lastRequest) return; // 늦게 온 답이 새 화면을 덮지 않게 버린다.
      this.accept(data);
    } catch (error) {
      if (request !== this.lastRequest) return;
      showState(this.root, 'error', error instanceof Refused ? error.message : UNREACHABLE);
    }
  }

  private accept(data: RowsData): void {
    this.data = data;
    if (data.filters) {
      // 필터 값은 서버가 알아들은 것을 따른다.
      this.filters.period = data.filters.period;
      this.filters.settlement = data.filters.settlement;
      this.filters.channel = data.filters.channel;
      this.filters.bucket = data.filters.aging || '';
    }
    this.filters.page = data.page || 1;
    syncChips(this.root, this.filters);
    showState(this.root, 'ready');
    renderKpis(this.root, data.totals || {});
    renderRows(this);
    renderAging(this.root, data.aging_summary || [], this.filters.bucket);
    renderFoot(this.root, data);
    renderPager(this.root, data);
    renderBucketChip(this.root, data, this.filters.bucket);
  }
}

/** 필터를 바꾸면 첫 쪽부터 다시 받는다. */
function reload(board: OpsBoard, page = 1): void {
  board.filters.page = page;
  clearNotice(board.root);
  void board.load();
}

function toggleBucket(board: OpsBoard, code: string): void {
  board.filters.bucket = board.filters.bucket === code ? '' : code;
  reload(board);
}

function pickChip(board: OpsBoard, chip: HTMLElement): void {
  const key = chip.closest('[data-settlement-ops-filter]')?.getAttribute('data-settlement-ops-filter');
  const value = chip.getAttribute('data-settlement-ops-value') || '';
  if (key !== 'settlement' && key !== 'channel') return;
  if (board.filters[key] === value) return;
  board.filters[key] = value;
  board.filters.bucket = ''; // 필터가 바뀌면 골라 둔 구간은 맞지 않는다.
  syncChips(board.root, board.filters);
  reload(board);
}

function turnPage(board: OpsBoard, button: HTMLElement): void {
  const next = parseInt(button.getAttribute('data-settlement-ops-page') || '', 10);
  if (Number.isFinite(next) && next !== board.filters.page) reload(board, next);
}

type Act = (board: OpsBoard, target: HTMLElement) => void;

/** 누를 수 있는 것과 하는 일. 먼저 맞는 것 하나만 한다. */
const CLICKS: readonly (readonly [string, Act])[] = [
  ['[data-settlement-ops-value]', pickChip],
  ['[data-settlement-ops-bucket]', (board, bar) => {
    toggleBucket(board, bar.getAttribute('data-settlement-ops-bucket') || '');
  }],
  ['[data-settlement-ops-bucket-clear]', (board) => toggleBucket(board, board.filters.bucket)],
  ['[data-settlement-ops-page]', turnPage],
  ['[data-settlement-ops-confirm]', (board, button) => {
    void confirmBalance(board, button.getAttribute('data-settlement-ops-confirm') || '');
  }],
  ['[data-settlement-ops-issue]', (board, button) => {
    openIssueForm(board, button.getAttribute('data-settlement-ops-issue') || '');
  }],
  ['[data-settlement-ops-issue-cancel]', closeIssueForm],
  ['[data-settlement-ops-csv]', exportCsv],
  ['[data-settlement-ops-retry]', (board) => void board.load()],
];

function bindControls(board: OpsBoard): void {
  board.root.addEventListener('click', (event) => {
    for (const [selector, act] of CLICKS) {
      const target = closestTo(event, selector);
      if (target && board.root.contains(target)) {
        act(board, target);
        return;
      }
    }
  });
  find(board.root, '[data-settlement-ops-issue-form]')?.addEventListener('submit', (event) => {
    event.preventDefault();
    void submitIssue(board);
  });
}

/** 화면 틀이 루트에 적는 지금 탭과 시공일 범위를 지켜본다. 루트가 사라지면 지켜보는 일도 함께 끝난다. */
function watchShell(board: OpsBoard, shell: HTMLElement): void {
  let opened = false;
  const openIfShown = (): void => {
    if (opened || shell.getAttribute('data-settlement-active-tab') !== OPS_TAB) return;
    opened = true;
    void board.load();
  };
  openIfShown();
  new MutationObserver(openIfShown).observe(shell, { attributeFilter: ['data-settlement-active-tab'] });
  new MutationObserver(() => {
    if (!opened) return;
    board.filters.page = 1;
    void board.load();
  }).observe(shell, { attributeFilter: ['data-settlement-date-range'] });
}

export function setUpOps(screenRoot: HTMLElement): void {
  const root = find(screenRoot, '[data-foms-settlement-ops]');
  if (!root) return;
  const board = new OpsBoard(root);
  syncChips(root, board.filters);
  bindControls(board);
  watchShell(board, screenRoot);
}
