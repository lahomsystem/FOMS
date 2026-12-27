/** 표에서 사람마다 맨 앞에 두는 칸. 마감 전에는 확인 끝 상자, 마감한 뒤에는 돈 드림 단추를 둔다. */

import { add, chip, make } from '../dom';
import { remakeCountChip } from '../panel/remake';
import { tickBadge } from '../panel/ticks';
import type { Tab } from '../state';
import type { Person } from '../types';
import { koreanDay } from '../words';
import { actButton, CHECK } from './buttons';
import { noticesOf, noticeText } from './notices';
import { isPaid } from './paid';

export const CHECK_FIRST = '확인 필요를 먼저 처리해야 누를 수 있습니다.';

function boxTitle({ disabled, checked }: HTMLInputElement): string {
  if (disabled) return CHECK_FIRST;
  return checked ? '확인 끝 — 누르면 풉니다' : '눌러서 확인 끝';
}

/** 확인 끝을 누른 뒤 내용이 바뀌었으면 상자 아래에 알린다. */
function checkCell(person: Person): HTMLTableCellElement {
  const box = make('input');
  box.type = 'checkbox';
  box.checked = !!person.checked;
  box.disabled = !person.checked && !person.can_check;
  box.setAttribute(CHECK, person.worker_key);
  box.setAttribute('aria-label', `${person.worker} 확인 끝${person.check_stale ? ', 확인 뒤 바뀜' : ''}${box.disabled ? `, ${CHECK_FIRST}` : ''}`);
  const label = add(make('label', 's-ip-ck'), box);
  label.title = boxTitle(box);
  const stale = person.check_stale
    && add(make('div', 's-ip-ckstale'), chip('확인 뒤 바뀜', 'warn', '확인 끝을 누른 뒤 줄 내용이 바뀌었습니다. 다시 보고 눌러 주세요.'));
  return add(make('td', 's-ip-ckcell'), label, stale);
}

/** 드린 날을 보이고, 관리자에게는 되돌리는 단추도 보인다. */
function paidCell({ isAdmin }: Tab, person: Person): HTMLTableCellElement {
  const { worker_key: key, statement_id: statement, paid_at: paidAt } = person;
  const cell = make('td', 's-ip-ckcell s-ip-paycell');
  if (!isPaid(person)) return add(cell, statement ? actButton('돈 드림', 'paid', key, 's-ops-btn--xs s-ip-paybtn') : null);
  return add(cell, chip(`${koreanDay(paidAt)} 드림`, 'ok'),
    isAdmin && statement ? actButton('되돌리기', 'paid-undo', key, 's-ops-btn--xs') : null);
}

/** 사람 줄에 맨 앞 칸과 색을 넣고, 이름 옆에 지난달 조정과 알림, 재시공 건수를 단다. */
export function decoratePerson(tab: Tab, person: Person, row: HTMLTableRowElement, name: HTMLElement): void {
  const closed = !!tab.state.data?.closed;
  row.insertBefore(closed ? paidCell(tab, person) : checkCell(person), row.firstChild);
  row.classList.toggle('is-checked', !closed && !!person.checked);
  row.classList.toggle('is-stale', !closed && !!person.check_stale);
  row.classList.toggle('is-paid', closed && isPaid(person));
  const ticks = tickBadge(person);
  if (ticks) add(name, ' ', ticks);
  const adjustments = person.adjustments?.length;
  if (adjustments) add(name, ' ', chip(`지난달 조정 ${adjustments}줄`, 'vio', '오른쪽 창에서 줄마다 볼 수 있습니다.'));
  const notices = noticesOf(tab, person);
  if (notices.length) add(name, ' ', chip(`알림 ${notices.length}건`, 'org', notices.map(noticeText).join('\n')));
  const remakes = remakeCountChip(person);
  if (remakes) add(name, ' ', remakes);
}
