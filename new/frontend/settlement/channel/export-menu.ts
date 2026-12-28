/** CSV 내려받기 메뉴. 앱 안의 브라우저는 스크립트로 만든 파일을 못 받아서, 서버 주소로 바로 잇는다. */

import { withQuery } from '../lib/api';
import { fill, find, make } from '../lib/dom';
import { hideWithClass } from './parts';
import type { LedgerKind } from './model';
import type { Query } from './query';

interface ExportFile {
  kind: string;
  name: string;
  detail: string;
  /** 같은 장부를 보는 중이면 유형과 검색어도 함께 건다. 날마다 더한 파일에는 걸 칸이 없다. */
  ledger?: LedgerKind;
}

const FILES: readonly ExportFile[] = [
  { kind: 'settle_case', name: '건별 정산', detail: '상품주문 단위 · 매칭 상태 포함', ledger: 'case' },
  { kind: 'commission', name: '수수료', detail: '결제·판매·채널 수수료 내역', ledger: 'commission' },
  { kind: 'vat_daily', name: '부가세 일별', detail: '일자 단위 과세·면세 집계' },
  { kind: 'vat_case', name: '부가세 건별', detail: '상품주문 단위 과세 내역', ledger: 'vat_case' },
  { kind: 'settle_daily', name: '일별 정산', detail: '통장 입금 대사용 · 계좌는 마스킹' },
  {
    kind: 'settle_case_sheet', name: '정산내역 시트', detail: '구매자명·결제일·수수료 7열(회계 제출용)', ledger: 'case',
  },
];

const NOTE = '화면보다 많은 원본 필드가 들어 있습니다 · 엑셀은 [데이터 → 텍스트/CSV 가져오기]로 '
  + "열고 주문번호 열을 '텍스트'로 지정하세요";

export class ExportMenu {
  readonly button: HTMLElement | null;
  private menu: HTMLElement | null = null;

  constructor(private readonly host: HTMLElement, private readonly query: Query) {
    this.button = find(host, '[data-settlement-ch-export-btn]');
    host.addEventListener('focusout', ({ relatedTarget }) => {
      if (!(relatedTarget instanceof Node && host.contains(relatedTarget))) this.toggle(false);
    });
  }

  get isOpen(): boolean {
    return this.button?.getAttribute('aria-expanded') === 'true';
  }

  /** 열 때마다 지금 조건으로 주소를 새로 만든다. */
  toggle(open: boolean): void {
    if (open) this.fill();
    this.button?.setAttribute('aria-expanded', String(open));
    if (this.menu) hideWithClass(this.menu, !open);
  }

  private fill(): void {
    if (!this.menu) {
      this.menu = make('div', 's-ch-export-menu');
      this.menu.setAttribute('role', 'menu');
      this.host.append(this.menu);
    }
    fill(this.menu, ...FILES.map((file) => this.item(file)), make('p', 's-ch-export-note', NOTE));
  }

  private item({ kind, name, detail, ledger }: ExportFile): HTMLElement {
    const { channel, from, to, basis, search, type } = this.query;
    const filtered = ledger === this.query.ledger;
    const item = make('a', 's-ch-export-item', [name, make('span', 's-ch-export-sub', detail)]);
    item.href = withQuery(this.host.getAttribute('data-settlement-ch-export-api') ?? '', {
      kind, channel, from, to, basis, ...(filtered && search && { q: search }), ...(filtered && type && { type }),
    });
    item.setAttribute('role', 'menuitem');
    item.setAttribute('data-settlement-ch-export-kind', kind);
    if (search && ledger && !filtered) {
      item.append(make('span', 's-ch-export-sub s-ch-export-sub--warn', '지금 검색어는 이 표에 안 실립니다(원장이 다릅니다)'));
    }
    return item;
  }
}
