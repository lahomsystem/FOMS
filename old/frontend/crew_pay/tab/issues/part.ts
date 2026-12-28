/** 확인 필요 화면. 합계에서 빠진 것을 종류별 카드로 보이고 그 자리에서 고치게 한다. */

import { add, make } from '../dom';
import { reload } from '../load';
import type { IssueTarget, Parts } from '../parts';
import { request } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { issueCard, moreButton } from './cards';
import type { Mark } from './cards';
import { cardButton } from './fix-kit';
import { readSettings } from './settings-cache';
import type { FixResult, Issue, IssueKind, IssueList } from './types';
import { confirmVisit } from './visit';

/** 한 종류에서 접지 않고 보일 카드 수. */
const SHOWN = 5;

interface Fixed extends Mark {
  kind: IssueKind;
  issue: Issue;
}

function keyOf({ code, reason }: IssueKind, issue: Issue): string {
  return [code, reason, issue.day, issue.worker, issue.order_id, issue.item_ref, issue.entry_id].join('|');
}

function lead(text: string): HTMLParagraphElement {
  return make('p', 's-ipi-lead', text);
}

class IssuesScreen {
  private isOpen = false;
  private month = '';
  /** 마지막으로 받은 목록. */
  private list: IssueList | null = null;
  /** 고친 카드. 다시 받은 목록에서 빠져도 고쳤다고 남겨 둔다. */
  private readonly fixed = new Map<string, Fixed>();
  /** 다음에 그릴 때 한 번만 내려갈 카드. */
  private target: IssueTarget | null = null;
  /** 조회 번호. 늦게 온 옛 답을 버리는 데 쓴다. */
  private loadNumber = 0;
  private readonly box: HTMLElement;

  constructor(private readonly tab: Tab) {
    this.box = tab.boxes.issues;
  }

  async show(target: IssueTarget | null): Promise<void> {
    this.isOpen = true;
    this.target = target;
    this.toggle();
    await this.load();
  }

  hide(): void {
    if (!this.isOpen) return;
    this.isOpen = false;
    this.forget();
    this.toggle();
    this.box.textContent = '';
  }

  /** 달 자료를 받을 때마다 부른다. 닫혀 있으면 아무것도 받지 않는다. */
  async load(): Promise<void> {
    const number = this.loadNumber += 1;
    const { month, data } = this.tab.state;
    if (this.month !== month) this.forget();
    this.month = month;
    this.box.hidden = !this.isOpen;
    if (!this.isOpen) return;
    if (!canWrite(this.tab, null) || !this.tab.urls.issues) {
      this.draw(0, lead(data?.closed ? '마감한 달이라 여기서는 고칠 수 없습니다. 고치려면 먼저 마감을 풀어 주세요.' : '달 자료를 읽은 뒤에 볼 수 있습니다.'));
      return;
    }
    try {
      const list = await this.receive(month);
      if (number === this.loadNumber && this.isOpen) this.drawList(list);
    } catch (error) {
      if (number === this.loadNumber) this.draw(0, lead(`확인 필요 목록을 읽지 못했습니다. ${(error as Error).message}`));
    }
  }

  /** 고치기 칸이 쓸 설정도 함께 받는다. 설정을 못 받아도 목록은 보인다. */
  private async receive(month: string): Promise<IssueList> {
    const [{ data }] = await Promise.all([
      request<IssueList>('GET', `${this.tab.urls.issues}?month=${encodeURIComponent(month)}`),
      readSettings(this.tab).catch(() => null),
    ]);
    return data ?? {};
  }

  private forget(): void {
    this.fixed.clear();
    this.list = null;
  }

  private toggle(): void {
    this.tab.root.classList.toggle('is-ip-issues', this.isOpen);
    this.box.classList.add('s-ipi-page');
    this.box.hidden = !this.isOpen;
  }

  private draw(count: number, ...body: HTMLElement[]): void {
    const back = cardButton('← 설치 시공비 탭으로 돌아가기', 'plain', () => this.hide());
    this.box.textContent = '';
    add(this.box, add(make('div', 's-ipi-head'), make('h3', '', `확인 필요 ${count}건`), back), ...body);
  }

  private drawList(list: IssueList): void {
    this.list = list;
    const cards = make('div', 's-ipi-list');
    let left = 0;
    for (const kind of list.kinds ?? []) left += this.drawKind(cards, kind);
    this.draw(
      left,
      lead('아래 줄은 고치기 전까지 합계에 넣지 않습니다. 고치면 바로 계산에 들어갑니다.'),
      ...(cards.childNodes.length ? [] : [lead('확인할 것이 없습니다. 모두 고쳤습니다.')]),
      cards,
    );
    this.goToTarget();
  }

  /** 고친 카드를 앞에, 남은 카드를 뒤에 놓고 남은 건수를 돌려준다. */
  private drawKind(cards: HTMLElement, kind: IssueKind): number {
    const issues = kind.items ?? [];
    const keys = new Set(issues.map((issue) => keyOf(kind, issue)));
    const isFixed = (issue: Issue): boolean => this.fixed.get(keyOf(kind, issue))?.keep === false;
    const gone = [...this.fixed].filter(([key, one]) => !keys.has(key) && !one.keep
      && one.kind.code === kind.code && one.kind.reason === kind.reason).map(([, one]) => one.issue);
    const open = issues.filter((issue) => !isFixed(issue)).map((issue) => this.card(kind, issue));
    const folded = open.slice(SHOWN);
    folded.forEach((card) => { card.hidden = true; });
    add(cards, ...[...issues.filter(isFixed), ...gone].map((issue) => this.card(kind, issue)), ...open);
    if (folded.length) add(cards, moreButton(folded));
    return open.length + Math.max(0, (kind.count || 0) - issues.length);
  }

  private card(kind: IssueKind, issue: Issue): HTMLElement {
    const mark = this.fixed.get(keyOf(kind, issue));
    return issueCard(this.tab, kind, issue, mark, (text, result) => this.markFixed(kind, issue, text, result));
  }

  private markFixed(kind: IssueKind, issue: Issue, text: string, { keep = false, reloads = false }: FixResult = {}): void {
    this.fixed.set(keyOf(kind, issue), { text, keep, kind, issue });
    if (this.list) this.drawList(this.list);
    if (!keep && !reloads) void reload(this.tab);
  }

  private goToTarget(): void {
    const card = this.target && this.findCard(this.target);
    this.target = null;
    if (!card) return;
    if (card.hidden) this.unfold(card);
    card.classList.add('is-focus');
    card.scrollIntoView({ block: 'center' });
  }

  /** 주문이 있으면 자수가 0 인 그 품목의 카드를, 없으면 그 사람의 첫 카드를 찾는다. */
  private findCard({ worker, orderId, itemRef }: IssueTarget): HTMLElement | undefined {
    const cards = [...this.box.querySelectorAll<HTMLElement>('.s-ipi-card')];
    if (!orderId) return cards.find(({ dataset }) => worker && dataset.worker === worker);
    return cards.find(({ dataset }) => dataset.code === 'ZERO_UNITS' && dataset.order === String(orderId) && dataset.item === (itemRef || ''));
  }

  private unfold(card: HTMLElement): void {
    let next = card.nextElementSibling;
    while (next && !next.classList.contains('s-ipi-more')) next = next.nextElementSibling;
    (next as HTMLElement | null)?.click();
  }
}

export function issuesPart(tab: Tab): Parts['issues'] {
  const screen = new IssuesScreen(tab);
  return {
    show: (target) => void screen.show(target ?? null),
    load: () => void screen.load(),
    hide: () => screen.hide(),
    confirmVisit: (target) => void confirmVisit(tab, target),
  };
}
