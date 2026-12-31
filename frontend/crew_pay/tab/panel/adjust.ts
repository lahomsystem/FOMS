/** 내역 창의 확인 끝 · 돈 드림 · 엑셀 단추와 알림, 지난달 조정 상자. 단추를 누른 일은 마감 조각이 듣는다. */

import { actButton, CHECK } from '../closing/buttons';
import { CHECK_FIRST } from '../closing/check-cell';
import { noticesOf, noticeText } from '../closing/notices';
import { isPaid } from '../closing/paid';
import { add, chip, make } from '../dom';
import type { Adjustment } from '../line-types';
import type { Tab } from '../state';
import type { Person } from '../types';
import { koreanDay, monthLabel, shortDay, signed, won } from '../words';
import { undecidedChip } from './remake';

const COLUMNS = ['원래 달', '날짜', '주문', '무엇'];
const NUMBER_COLUMNS = ['전에 드린 돈', '지금 셈', '조정'];
const KINDS: Readonly<Record<string, string>> = {
  as: 'AS 방문', day: '그날 최소 자수 채움 · 운임 · 추가', carry: '지난달 남은 금액', manual: '직접 넣은 줄',
  measure: '실측비', monthly: '운영비용',
};

/** 표의 확인 끝과 같은 이름을 달아, 누르면 같은 일을 한다. */
function checkBox({ worker, worker_key: key, checked, can_check: canCheck }: Person): HTMLLabelElement {
  const box = make('input');
  box.type = 'checkbox';
  box.checked = !!checked;
  box.disabled = !checked && !canCheck;
  box.setAttribute(CHECK, key);
  box.setAttribute('aria-label', `${worker} 확인 끝`);
  const label = make('label', `s-ipp-okchk${checked ? ' is-on' : ''}`);
  if (box.disabled) label.title = CHECK_FIRST;
  return add(label, box, '확인 끝');
}

/** 방금 누른 확인 끝을 서버가 받지 않았으면 그 까닭을, 아니면 지금 할 일을 적는다. */
function checkHint({ state: { closeMessage } }: Tab, { worker, checked, checked_at: checkedAt, can_check: canCheck }: Person): HTMLElement {
  if (closeMessage?.bad && closeMessage.text.startsWith(`${worker} 님`)) return make('span', 's-ipp-phint is-bad', closeMessage.text);
  if (checked) return make('span', 's-ipp-phint', `확인했습니다.${checkedAt ? ` (${koreanDay(checkedAt)})` : ''}`);
  return make('span', 's-ipp-phint', canCheck ? '금액을 보고 눌러 주세요.' : CHECK_FIRST);
}

function paidState({ isAdmin }: Tab, person: Person): (HTMLElement | null)[] {
  const { worker_key: key, statement_id: statement, paid_at: paidAt } = person;
  if (!isPaid(person)) return [chip('돈 드리기 전', 'warn'), statement ? actButton('돈 드림', 'paid', key, 's-ipp-btn s-ipp-btn--pay') : null];
  return [chip(`${koreanDay(paidAt)} 돈 드림`, 'ok'), isAdmin && statement ? actButton('되돌리기', 'paid-undo', key, 's-ipp-btn') : null];
}

function checkState(tab: Tab, person: Person): (HTMLElement | null)[] {
  const stale = person.check_stale
    ? chip('확인 뒤 바뀜', 'bad', '확인 끝을 누른 뒤 줄 내용이 바뀌었습니다. 다시 보고 눌러 주세요.') : null;
  return [checkBox(person), stale, checkHint(tab, person)];
}

/** 창 머리 셋째 줄의 왼쪽. 마감 전에는 확인 끝, 마감한 뒤에는 돈 드림을 두고, 정할 재시공 금액이 있으면 끝에 알린다. */
export function panelState(tab: Tab, person: Person): (HTMLElement | null)[] {
  return [...(tab.state.data?.closed ? paidState : checkState)(tab, person), undecidedChip(tab, person)];
}

export function excelButton({ worker }: Person): HTMLButtonElement {
  const button = actButton('이 기사님 엑셀', 'excel', '', 's-ipp-btn');
  button.setAttribute('data-settlement-ip-for', worker);
  return button;
}

export function panelNotices(tab: Tab, person: Person): HTMLElement[] {
  return noticesOf(tab, person).map((notice) => make('div', 's-ipp-notice', noticeText(notice)));
}

function adjustRow(line: Adjustment): HTMLTableRowElement {
  const what = line.kind === 'item' ? line.item_name || '품목' : KINDS[line.kind] || line.kind;
  return add(make('tr', 's-ipp-row'),
    make('td', '', monthLabel(line.source_month)), make('td', '', shortDay(line.day)),
    make('td', '', line.order_id ? `#${line.order_id}` : '—'), make('td', '', what),
    make('td', 's-ipp-num', won(line.before)), make('td', 's-ipp-num', won(line.after)),
    make('td', 's-ipp-num s-ipp-tot', `${signed(line.amount)}원`));
}

/** 내역 표 아래에 접어 두는 지난달 조정. 조정한 줄이 없으면 null 이다. */
export function adjustBox({ adjustments = [], adjustment }: Person): HTMLElement | null {
  if (!adjustments.length) return null;
  const names = [...COLUMNS.map((name) => make('th', '', name)), ...NUMBER_COLUMNS.map((name) => make('th', 's-ipp-num', name))];
  const table = add(make('table', 's-ipp-det s-ipp-adjtbl'),
    add(make('thead'), add(make('tr'), ...names)), add(make('tbody'), ...adjustments.map(adjustRow)));
  return add(make('details', 's-ipp-adj'),
    add(make('summary'), make('b', '', `지난달 조정 ${adjustments.length}줄`), ` · 합계 ${signed(adjustment)}원`),
    make('p', 's-ipp-phelp', '돈을 드린 달에 나중에 바뀐 금액과 지난달에 다 빼지 못한 금액입니다.'), table);
}
