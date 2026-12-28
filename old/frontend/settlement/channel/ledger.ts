/** 장부. 네 단추로 종류를 고르고, 유형과 검색어로 거른다. */

import { fill, find, findAll, make } from '../lib/dom';
import { formatCount } from '../lib/money';
import { caseLedger } from './case-ledger';
import { commissionLedger } from './commission';
import { exceptionList } from './exceptions';
import type { Dashboard } from './model';
import { note, hideWithClass } from './parts';
import type { Query, View } from './query';
import { wonText } from './text';
import { vatLedger } from './vat';

const NAMES: Record<View, string> = { case: '건별 정산', commission: '수수료', vat: '부가세', exceptions: '예외' };
const BASIS_NOUN: Readonly<Record<string, string>> = { complete: '완료일', basis: '정산 기준일', pay: '결제일' };

const BODIES: Record<View, (data: Dashboard, query: Query) => HTMLElement[]> = {
  case: caseLedger, commission: commissionLedger, vat: vatLedger, exceptions: exceptionList,
};

/** 거르는 칸들. 다시 만들면 치던 글자와 초점이 사라지므로 한 번 만들어 계속 쓴다. */
class LedgerTools {
  readonly line: HTMLElement;
  private readonly name = make('span', 's-ch-tools-lbl');
  private readonly type = make('select', 's-ch-select');
  private readonly search = make('input', 's-ch-input');
  private readonly note = make('span', 's-ch-note', '예외 큐는 조회 조건 전체를 대상으로 계산됩니다.');

  constructor(private readonly query: Query) {
    this.type.setAttribute('data-settlement-ch-type', '');
    this.type.setAttribute('aria-label', '유형 필터');
    this.search.type = 'search';
    this.search.setAttribute('data-settlement-ch-q', '');
    this.search.setAttribute('aria-label', '주문번호·상품주문번호·구매자명 검색');
    this.search.placeholder = '주문번호 · 상품주문번호 · 구매자명 검색';
    this.line = make('div', 's-ch-tools', [this.name, this.type, this.search, this.note]);
  }

  draw(): void {
    const { view, search } = this.query;
    const isList = view === 'exceptions';
    this.name.textContent = `${NAMES[view]} 원장`;
    hideWithClass(this.type, isList);
    hideWithClass(this.search, isList);
    hideWithClass(this.note, !isList);
    if (!isList) this.fillTypes();
    if (document.activeElement !== this.search) this.search.value = search;
  }

  /** 후보가 바뀐 때만 목록을 다시 만든다. 고르는 도중에 목록이 바뀌지 않게 하려는 것이다. */
  private fillTypes(): void {
    const { types, type } = this.query;
    const codes = [...types.keys()].sort();
    if (type && !types.has(type)) codes.push(type);
    const wanted = ['', ...codes];
    const shown = Array.from(this.type.options, ({ value }) => value);
    if (wanted.join('|') !== shown.join('|') || !shown.length) {
      fill(this.type, ...wanted.map((code) => new Option(code ? types.get(code) ?? code : '유형 전체', code)));
    }
    this.type.value = type;
  }
}

export class LedgerPanel {
  private readonly switcher: HTMLElement | null;
  private readonly host: HTMLElement | null;
  private readonly body = make('div', 's-ch-ledger-body');
  private tools: LedgerTools | null = null;

  constructor(private readonly root: HTMLElement, private readonly query: Query) {
    this.switcher = find(root, '#foms-settle-ch-ledger-switch');
    this.host = find(root, '#foms-settle-ch-ledger');
  }

  drawSwitch(): void {
    const { switcher, query: { view, data } } = this;
    if (!switcher) return;
    for (const button of findAll(switcher, '[data-settlement-ch-ledger]')) {
      button.setAttribute('aria-pressed', String(button.getAttribute('data-settlement-ch-ledger') === view));
    }
    // 아직 받지 않았으면 비워 둔다. 0건이라고 적으면 없는 사실을 말하게 된다.
    const count = find(switcher, '[data-settlement-ch-exception-count]');
    if (count) count.textContent = data ? ` ${formatCount(data.exception_totals?.total)}` : '';
    const basis = find(switcher, '[data-settlement-ch-switch-tools]');
    if (basis) hideWithClass(basis, view === 'exceptions');
  }

  draw(): void {
    if (!this.host) return;
    if (!this.tools) {
      this.tools = new LedgerTools(this.query);
      this.host.append(this.tools.line, this.body);
    }
    this.tools.draw();
    const { data, view } = this.query;
    if (!data) {
      fill(this.body);
      return;
    }
    const notes = view === 'exceptions' ? [] : this.axisNotes(data);
    fill(this.body, ...notes, ...BODIES[view](data, this.query));
  }

  /** 표가 어느 날짜를 기준으로 하는지와 합계. 위쪽 숫자는 늘 정산 예정일이라 서로 다를 수 있다. */
  private axisNotes({ ledger, basis }: Dashboard): HTMLElement[] {
    const { axis, totals, kind } = ledger;
    const parts = [`표 날짜 축: ${axis.label}`];
    if (!axis.supported) {
      parts.push(`이 표에는 「${this.basisName(basis)}」 축이 없어 ${axis.label}으로 보여 줍니다`);
    }
    if (axis.excluded) {
      parts.push(`${BASIS_NOUN[axis.basis] ?? '축 날짜'}이 없는 ${formatCount(axis.excluded)}건은 이 표에서 뺐습니다`
        + '(정산 예정일 축에서 보세요)');
    }
    if (axis.shifted_out) {
      parts.push(`이 축 날짜가 조회 기간 밖인 ${formatCount(axis.shifted_out)}건은 이 기간 표에 없습니다`
        + '(정산 예정일 축에서 보세요)');
    }
    parts.push('위 KPI·차트는 늘 정산 예정일 기준');
    const axisLine = note(parts.join(' · '));
    axisLine.classList.add('s-ch-ledger-axis');
    if (!totals) return [axisLine];
    const sums = [`이 축·이 기간 합계 ${formatCount(totals.count)}건 · Σ${totals.amount_label} ${wonText(totals.amount)}`];
    if (kind === 'case') {
      sums.push('원장 금액 = 정산 예정 금액(수수료 차감 후·보류 전), KPI 정산 완료액 = 보류 반영 후 실입금');
    }
    return [axisLine, make('div', 's-ch-note s-ch-ledger-totals', sums.join(' · '))];
  }

  /** 날짜 칸에 적힌 이름. */
  private basisName(basis: string): string {
    return find(this.root, `[data-settlement-ch-basis] option[value="${basis}"]`)?.textContent.trim() ?? basis;
  }
}
