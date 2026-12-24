/** 네이버 정산 탭 한 화면. 조건에 맞는 답을 받아 카드와 장부를 한꺼번에 그린다. */

import { fill, find } from '../lib/dom';
import { getData, reasonOf } from './api';
import { BackfillBanner } from './backfill';
import { drawDaily, drawFlow } from './flow';
import { holdbackPanel, HOLDBACK_PANEL_ID } from './holdback';
import { kpiTiles } from './kpi';
import { LedgerPanel } from './ledger';
import type { Dashboard, LedgerKind } from './model';
import { drawDeposits, drawReconcile } from './money-in';
import { setHidden } from './parts';
import type { Query, View } from './query';
import { SyncHead } from './sync-head';
import { Tip } from './tooltip';

type State = 'loading' | 'error' | 'empty' | 'ready';

const OFFLINE = '정산 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.';

/** 장부마다 있는 날짜. 없는 날짜는 고르지 못하게 잠근다. */
const LEDGER_BASES: Record<LedgerKind, readonly string[]> = {
  case: ['expect', 'complete', 'basis', 'pay'],
  commission: ['expect', 'complete', 'basis'],
  vat_case: ['basis'],
};

function part<T extends HTMLElement = HTMLElement>(root: HTMLElement, selector: string): T {
  const node = find<T>(root, selector);
  if (!node) throw new Error(`네이버 정산 탭에 ${selector} 자리가 없습니다.`);
  return node;
}

export class Board {
  readonly head: SyncHead;
  private readonly ledger: LedgerPanel;
  private readonly backfill: BackfillBanner;
  private readonly tip: Tip;
  private readonly cards: Record<'kpi' | 'daily' | 'flow' | 'deposit' | 'reconcile' | 'switcher' | 'ledger', HTMLElement>;
  private lastRequest = 0;
  private opened = false;
  private holdbackOpen = false;

  constructor(readonly root: HTMLElement, readonly query: Query) {
    this.head = new SyncHead(part(root, '[data-settlement-ch-sync-state]'));
    this.ledger = new LedgerPanel(root, query);
    this.backfill = new BackfillBanner(part(root, '#foms-settle-ch-bar'), query);
    this.tip = new Tip(root);
    this.cards = {
      kpi: part(root, '#foms-settle-ch-kpi'), daily: part(root, '#foms-settle-ch-daily'),
      flow: part(root, '#foms-settle-ch-waterfall'), deposit: part(root, '#foms-settle-ch-deposit'),
      reconcile: part(root, '#foms-settle-ch-reconcile'), switcher: part(root, '#foms-settle-ch-ledger-switch'),
      ledger: part(root, '#foms-settle-ch-ledger'),
    };
    this.drawControls();
    this.ledger.drawSwitch();
  }

  /** 폭이 바뀌면 다시 그려야 하는 그래프 자리. */
  get charts(): HTMLElement[] {
    return [this.cards.daily, this.cards.flow];
  }

  /** 탭을 처음 열 때 한 번 받는다. 그 뒤로는 그래프만 다시 그린다. */
  readonly open = (): void => {
    if (!this.opened) void this.load();
    this.opened = true;
    this.redrawCharts();
  };

  /** 숨은 탭에서는 폭이 0 이라, 보이게 된 때와 폭이 바뀐 때에 그래프를 다시 그린다. */
  readonly redrawCharts = (): void => {
    const { data } = this.query;
    if (!data) return;
    drawDaily(this.cards.daily, data, this.tip);
    drawFlow(this.cards.flow, data, this.tip);
  };

  readonly drawHead = (): void => {
    this.head.draw(this.query.data);
  };

  readonly drawBackfill = (): void => {
    this.backfill.draw(this.head.backfilling);
  };

  readonly rangeChanged = (): void => {
    this.drawControls();
    if (this.opened) this.reload();
  };

  /** 조건이 바뀌었으면 첫 쪽부터 다시 받는다. */
  reload(page = 1): void {
    this.query.page = page;
    this.head.clearNotice();
    void this.load();
  }

  switchLedger(view: View): void {
    if (view === this.query.view) return;
    if (this.query.open(view)) {
      this.reload();
      return;
    }
    this.ledger.drawSwitch();
    this.ledger.draw();
  }

  /** 받은 답으로 화면 전체를 다시 그린다. */
  show(data: Dashboard, state: State = 'ready'): void {
    this.query.accept(data);
    this.showState(state);
    this.drawAll(data);
  }

  private async load(): Promise<void> {
    this.lastRequest += 1;
    const request = this.lastRequest;
    this.showState('loading');
    try {
      const data = await getData<Dashboard>(this.query.url);
      // 늦게 온 답이 새 화면을 덮지 않게 버린다.
      if (request === this.lastRequest) this.show(data, data.sync.never ? 'empty' : 'ready');
    } catch (error) {
      if (request === this.lastRequest) this.showState('error', reasonOf(error, OFFLINE));
    }
  }

  /** 실패하면 숫자도 함께 감춘다. 남겨 두면 옛 값이 지금 조건의 값으로 읽힌다. */
  private showState(state: State, reason = ''): void {
    for (const name of ['loading', 'error', 'empty']) {
      setHidden(part(this.root, `[data-settlement-ch-${name}]`), name !== state);
    }
    for (const card of Object.values(this.cards)) setHidden(card, state === 'error');
    this.root.setAttribute('aria-busy', String(state === 'loading'));
    if (reason) part(this.root, '[data-settlement-ch-error-detail]').textContent = reason;
  }

  private drawAll(data: Dashboard): void {
    this.drawControls();
    this.drawHead();
    this.drawBackfill();
    this.drawKpis(data);
    this.redrawCharts();
    drawDeposits(this.cards.deposit, data);
    drawReconcile(this.cards.reconcile, data);
    this.ledger.drawSwitch();
    this.ledger.draw();
  }

  private drawKpis(data: Dashboard): void {
    const toggle = (): boolean => {
      this.holdbackOpen = !this.holdbackOpen;
      setHidden(part(this.root, `#${HOLDBACK_PANEL_ID}`), !this.holdbackOpen);
      return this.holdbackOpen;
    };
    fill(this.cards.kpi,
      kpiTiles(data, this.holdbackOpen, toggle), holdbackPanel(data, this.holdbackOpen),
    );
  }

  /** 고르는 칸들을 실제로 걸린 조건에 맞춘다. */
  private drawControls(): void {
    const { basis, granularity, from, to, ledger, data } = this.query;
    const basisField = part<HTMLSelectElement>(this.root, '[data-settlement-ch-basis]');
    basisField.value = basis;
    for (const option of basisField.options) option.disabled = !LEDGER_BASES[ledger].includes(option.value);
    part<HTMLSelectElement>(this.root, '[data-settlement-ch-granularity]').value = granularity;
    part<HTMLInputElement>(this.root, '[data-settlement-ch-from]').value = from;
    part<HTMLInputElement>(this.root, '[data-settlement-ch-to]').value = to;
    if (!data) return;
    part(this.root, '[data-settlement-ch-axis-note]').textContent = `${from} ~ ${to} · 정산 예정일 기준 · 매출 인식(완료일)과 다릅니다`;
  }
}
