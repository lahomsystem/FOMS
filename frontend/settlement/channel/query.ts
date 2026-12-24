/** 네이버 정산 탭이 지금 무엇을 보고 있는지. 조건은 화면이 고르고, 서버가 답에 적어 준 값이 늘 이긴다. */

import { withQuery } from '../lib/api';
import { chosenRange } from '../lib/period-range';
import { koreanToday } from '../lib/today';
import type { Dashboard, LedgerKind, Row } from './model';
import { addDays } from './text';

/** 장부 단추. 예외는 서버에 따로 묻지 않고 받아 둔 답에서 꺼내 보인다. */
export type View = 'case' | 'commission' | 'vat' | 'exceptions';

const LEDGER_OF: Record<Exclude<View, 'exceptions'>, LedgerKind> = {
  case: 'case', commission: 'commission', vat: 'vat_case',
};

/** 한 쪽에 싣는 줄 수. */
export const PER_PAGE = 60;
const DAYS_BACK = 30;
/** 정산 예정일은 앞날이라 오늘 뒤까지 함께 본다. */
const DAYS_AHEAD = 14;

/** 장부마다 유형으로 삼는 칸. 앞의 것이 비었으면 뒤의 것을 본다. */
const TYPE_FIELDS: Record<LedgerKind, readonly string[]> = {
  case: ['product_order_type', 'settle_type'],
  commission: ['commission_type', 'pay_means_type'],
  vat_case: ['detail_type', 'status'],
};

/** 기간을 고르기 전에 보는 구간. */
export function defaultRange(today: string): { from: string; to: string } {
  return { from: addDays(today, -DAYS_BACK), to: addDays(today, DAYS_AHEAD) };
}

export class Query {
  readonly today = koreanToday();
  readonly channel: string;
  from: string;
  to: string;
  view: View = 'case';
  /** 마지막으로 연 장부. 예외를 보는 동안에도 남아 있어 돌아올 때 다시 묻지 않는다. */
  ledger: LedgerKind = 'case';
  type = '';
  search = '';
  page = 1;
  data: Dashboard | null = null;
  /** 유형 칸에 보일 후보. 서버에 목록이 없어 받은 줄에서 모은다. */
  readonly types = new Map<string, string>();
  private typesOf: LedgerKind | null = null;

  constructor(private readonly root: HTMLElement, public basis: string, public granularity: string) {
    this.channel = root.getAttribute('data-settlement-ch-channel') || 'NAVER';
    ({ from: this.from, to: this.to } = defaultRange(this.today));
  }

  get url(): string {
    return withQuery(this.root.getAttribute('data-settlement-ch-api') ?? '', {
      channel: this.channel, basis: this.basis, from: this.from, to: this.to, granularity: this.granularity,
      ledger: this.ledger, page: this.page, per_page: PER_PAGE,
      ...(this.type && { type: this.type }), ...(this.search && { q: this.search }),
    });
  }

  /** 자료가 새로 들어올 때마다 바뀌는 표시. */
  get revision(): string | number | null {
    return this.data?.sync.rev ?? null;
  }

  /** 화면 위쪽 기간 바가 적어 둔 구간을 따른다. 바뀌었으면 true. */
  follow(shell: HTMLElement): boolean {
    const chosen = chosenRange(shell);
    if (!chosen || (chosen.from === this.from && chosen.to === this.to)) return false;
    this.from = chosen.from;
    this.to = chosen.to;
    return true;
  }

  /** 장부를 바꾼다. 서버에 다시 물어야 하면 true. 장부마다 유형이 달라 골라 둔 유형은 비운다. */
  open(view: View): boolean {
    this.view = view;
    this.page = 1;
    if (view === 'exceptions') return false;
    this.ledger = LEDGER_OF[view];
    if (this.data?.ledger.kind === this.ledger) return false;
    this.type = '';
    this.search = '';
    return true;
  }

  /** 답을 받아들인다. 장부에 없는 날짜를 골랐으면 서버가 실제로 건 날짜로 되돌아간다. */
  accept(data: Dashboard): void {
    this.data = data;
    this.basis = data.ledger.axis.basis || data.basis;
    this.granularity = data.granularity;
    this.from = data.range.from;
    this.to = data.range.to;
    this.page = data.ledger.pagination.page;
    this.rememberTypes(data.ledger.kind, data.ledger.rows);
  }

  /** 유형을 거르면 후보가 줄어들므로, 같은 장부를 보는 동안에는 지우지 않고 보탠다. */
  private rememberTypes(kind: LedgerKind, rows: readonly Row[]): void {
    if (this.typesOf !== kind) this.types.clear();
    this.typesOf = kind;
    for (const row of rows) {
      const field = TYPE_FIELDS[kind].find((name) => row[name]);
      if (field) this.types.set(String(row[field]), String(row[`${field}_label`] || row[field]));
    }
  }
}
