/** 확인 필요 목록의 카드. 무엇이 왜 합계에서 빠졌는지 적고 오른쪽에 고치기 칸을 둔다. */

import { add, chip, make, orderLink } from '../dom';
import type { ChipTone } from '../dom';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { shortDay, weekday } from '../words';
import { customerLine } from './find';
import { fillFixCell } from './fix';
import type { Cell, Issue, IssueKind } from './types';

const LEFT_OUT: Readonly<Record<string, string>> = {
  LINE: '이 줄이 빠졌습니다',
  ITEM: '이 품목이 빠졌습니다',
  FILL: '5자 채움이 빠졌습니다',
  FREIGHT: '운임이 빠졌습니다',
  OVERRIDE: '고친 금액이 빠졌습니다',
  MEASURE: '실측비가 빠졌습니다',
  PAY: '지급액에서 빠졌습니다',
};

const TONES: Readonly<Record<string, ChipTone>> = {
  NO_CATEGORY: 'warn',
  NO_DISTANCE: 'teal',
  NO_BRANCH_ORIGIN: 'teal',
  NO_BRANCH_DISTANCE: 'teal',
  BRANCH_MOVED: 'org',
  NO_WORKER: 'bad',
  UNKNOWN_NAME: 'vio',
  ZERO_UNITS: 'org',
  AS_CHECK: 'asv',
  ORPHAN_OVERRIDE: 'edit',
  NO_TAX_TYPE: 'vio',
  NO_RATE: 'warn',
  NOT_INSTALL: 'org',
  NAME_SPLIT_FAILED: 'vio',
  AS_NAME_ON_MAIN: 'vio',
  WORKERS_CHANGED: 'bad',
  AS_PAY_DECIDE: 'vio',
  NO_DATE: 'bad',
  NO_ITEMS: 'bad',
  FILL_HELD: 'warn',
  FREIGHT_HELD: 'warn',
};

const REASONS: Readonly<Record<string, string>> = {
  NO_CATEGORY: '이름에 맞는 분류 규칙이 없어 1자 단가를 정하지 못했습니다.',
  NO_DISTANCE: '주소를 찾지 못해 거리를 재지 못했습니다. 운임을 정할 수 없습니다.',
  NO_BRANCH_ORIGIN: '거점 주소가 비었거나 위치를 찾지 못해 실측비를 계산하지 못했습니다.',
  NO_BRANCH_DISTANCE: '거점에서 이 집까지 거리를 재지 못했습니다. 실측비를 정할 수 없습니다.',
  BRANCH_MOVED: '실측비를 고친 뒤에 주문의 실측일이나 담당자가 바뀌었습니다. 고친 금액은 합계에서 뺐습니다.',
  NO_WORKER: '시공자가 비어 있어 누구 몫인지 알 수 없습니다.',
  ZERO_UNITS: '자수가 0으로 들어와 있어 시공비가 0원이 됩니다.',
  AS_PAY_DECIDE: '월급 받는 AS 기사님이 다녀온 유상 AS 입니다. 시공비를 따로 드릴지 회계 담당자가 정해 주세요.',
  AS_CHECK: 'AS 방문 금액이나 실제로 간 기사님이 정해지지 않았습니다. 항목을 고르거나 금액을 넣어 주세요. 이 방문 장소도 그날 가장 먼 곳 운임 계산에 들어갑니다(운임은 하루 한 번).',
};

/** 고친 카드에 남길 것. */
export interface Mark {
  text: string;
  /** 알려만 주고 고칠 것은 남아 있다. */
  keep: boolean;
}

/** 왜 빠졌는지. 여기 적어 둔 글이 없으면 서버가 준 푸는 법을 쓴다. */
function reasonOf(kind: IssueKind, issue: Issue): string {
  if (kind.code === 'UNKNOWN_NAME') {
    return `시공자 이름 "${issue.worker || ''}"이 출고 설정에 없습니다. 이름이 바뀌었거나 그만두신 분일 수 있습니다.`;
  }
  return REASONS[kind.code] || kind.how || LEFT_OUT[kind.left_out ?? ''] || '';
}

function orderAndPlace(tab: Tab, issue: Issue): HTMLSpanElement | null {
  const line = customerLine(tab, issue);
  const worker = issue.worker && issue.item_name ? `시공자 ${issue.worker}` : '';
  const rest = [issue.customer_name || line.customer_name, issue.address || line.address, worker].filter(Boolean).join(' · ');
  if (!issue.order_id) return rest ? make('span', '', ` · ${rest}`) : null;
  const link = orderLink(issue.order_id, '', issue.order_no || `주문 #${issue.order_id}`);
  return add(make('span', '', ' · '), link, rest && ` · ${rest}`);
}

function kindCell(kind: IssueKind, issue: Issue): HTMLDivElement {
  const tip = [LEFT_OUT[kind.left_out ?? ''], kind.how].filter(Boolean).join(' · ');
  const day = issue.day ? `${shortDay(issue.day)}(${weekday(issue.day)})` : '이 달 전체';
  return add(make('div', 's-ipi-kind'), chip(kind.reason, TONES[kind.code] ?? 'info', tip), make('div', 's-ipi-day', day));
}

/** 다른 화면에서 이 카드로 바로 내려올 때 찾는 이름표. */
function label(card: HTMLElement, kind: IssueKind, issue: Issue): void {
  if (issue.worker) card.dataset.worker = issue.worker;
  if (!issue.order_id) return;
  card.dataset.order = String(issue.order_id);
  card.dataset.item = issue.item_ref || '';
  card.dataset.code = kind.code;
}

export function issueCard(tab: Tab, kind: IssueKind, issue: Issue, mark: Mark | undefined, done: Cell['done']): HTMLDivElement {
  const fixed = Boolean(mark && !mark.keep);
  const card = make('div', `s-ipi-card${fixed ? ' is-fixed' : ''}`);
  const why = reasonOf(kind, issue);
  const side = make('div', 's-ipi-side');
  label(card, kind, issue);
  if (!fixed && canWrite(tab, issue.day || null)) fillFixCell({ tab, kind, issue, side, done }, why);
  if (mark) add(side, chip(mark.text, 'ok'));
  const what = add(make('div', 's-ipi-what'), make('b', '', issue.item_name || issue.worker || '하루 전체'),
    orderAndPlace(tab, issue), make('div', 's-ipi-why', why));
  return add(card, kindCell(kind, issue), what, side);
}

/** 접어 둔 카드를 펴고 접는 단추. */
export function moreButton(rest: readonly HTMLElement[]): HTMLButtonElement {
  const text = `나머지 ${rest.length}건 더 보기`;
  const button = make('button', 's-ops-btn s-ipi-btn s-ipi-more', text);
  button.type = 'button';
  button.setAttribute('aria-expanded', 'false');
  button.addEventListener('click', () => {
    const open = button.getAttribute('aria-expanded') !== 'true';
    rest.forEach((card) => { card.hidden = !open; });
    button.setAttribute('aria-expanded', String(open));
    button.textContent = open ? '접기' : text;
  });
  return button;
}
