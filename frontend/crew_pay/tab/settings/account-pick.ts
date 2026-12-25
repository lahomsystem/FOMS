/** 기사님과 이을 로그인 계정을 고르는 칸. 이은 기사님만 폰에서 내 시공비를 본다. */

import { add, make } from '../dom';
import type { CrewAccount, WorkerSetting } from '../types';

const NOT_LINKED = 'null';

/** 이름이 똑같은 계정이 하나뿐이면 그 계정이다. 이미 다른 기사님과 이은 계정은 세지 않는다. */
function sameNamed(name: string, accounts: readonly CrewAccount[], used: ReadonlySet<number>): CrewAccount | null {
  const same = accounts.filter((account) => account.name === name && !used.has(account.id));
  return same.length === 1 ? same[0] ?? null : null;
}

function option(value: string, text: string, chosen: string): HTMLOptionElement {
  const node = make('option', '', text);
  node.value = value;
  node.selected = value === chosen;
  return node;
}

/** 골라 둔 계정은 `used` 에 넣어 다음 기사님에게 또 고르지 않게 한다. 저장해야 이어진다. */
export function accountPick(worker: WorkerSetting, accounts: readonly CrewAccount[], used: Set<number>): HTMLDivElement {
  const guess = worker.user_id == null ? sameNamed(worker.name, accounts, used) : null;
  if (guess) used.add(guess.id);
  const id = worker.user_id ?? guess?.id ?? null;
  const chosen = String(id);
  const select = make('select', 's-ip-set-acct');
  select.setAttribute('data-ip-uid-pick', '1');
  select.setAttribute('aria-label', `${worker.name} 기사님 로그인 계정`);
  add(
    select,
    option(NOT_LINKED, '계정 잇지 않음', chosen),
    ...accounts.map((account) => option(String(account.id), `${account.name} (${account.username})`, chosen)),
  );
  if (id !== null && !accounts.some((account) => account.id === id)) add(select, option(chosen, '지금 시공팀이 아닌 계정', chosen));
  const hint = guess && make('span', 's-ip-set-acct-hint', '이름이 같아 골라 두었습니다. 저장해야 이어집니다.');
  return add(make('div', 's-ip-set-acctwrap'), select, hint);
}

/** 고른 계정 번호. 잇지 않았으면 null 이다. */
export function pickedAccount(row: ParentNode): number | null {
  const value = row.querySelector<HTMLSelectElement>('[data-ip-uid-pick]')?.value;
  return value && value !== NOT_LINKED ? parseInt(value, 10) : null;
}
