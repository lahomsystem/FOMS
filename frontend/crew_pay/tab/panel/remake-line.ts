/** 내역 표의 재시공 줄. 다시 만든 것을 보이고 그 자리에서 금액을 정한다. 정하기 전에는 합계에 들지 않는다. */

import { add, chip, make } from '../dom';
import type { DetailRow, RemakeLine } from '../line-types';
import { reload } from '../load';
import { groupDigits, numberIn } from '../number-box';
import { request } from '../server';
import type { RequestFailed } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Day } from '../types';
import { shortDay, won } from '../words';
import { isPaidElsewhere, isUndecided, UNDECIDED } from './remake';
import { smallText, textButton } from './small-table';

const REMAKE_API = '/api/installer-pay/remake-line';

/** 그날 줄의 맨 끝에 재시공 줄을 붙인다. */
export function withRemakes({ remake_lines: lines = [] }: Day, rows: readonly DetailRow[]): DetailRow[] {
  return [...rows, ...lines.map((line): DetailRow => {
    const total = line.decided && !isPaidElsewhere(line) ? line.amount : null;
    return { kind: 'remake', line: { ...line, total } };
  })];
}

function stateChips(line: RemakeLine): HTMLDivElement {
  const row = add(make('div', 's-ipp-chiprow'), chip('재시공', 'remake'));
  if (isPaidElsewhere(line)) return row;
  return add(row, ' ', line.decided ? chip('금액 정함', 'ok') : chip('금액 정하기 전', 'warn'));
}

function firstWorkText({ first_day: day, first_workers: workers = [] }: RemakeLine): string {
  return [day ? `처음 시공 ${shortDay(day)}` : '', workers.join(', ')].filter(Boolean).join(' · ');
}

export function remakeProductCell(line: RemakeLine): HTMLTableCellElement {
  const items = (line.items ?? []).filter(Boolean).join(', ');
  const first = firstWorkText(line);
  const cell = add(make('td'), stateChips(line),
    make('div', 's-ipp-rmk-what', `${items ? `${items} 장만` : '장'} 다시 만듦`),
    first ? smallText(first) : null,
    line.reason ? make('span', 's-ipp-small s-ipp-rmk-why', `까닭 ${line.reason}`) : null);
  if (isUndecided(line)) cell.setAttribute(UNDECIDED, '1');
  return cell;
}

async function decide(tab: Tab, line: RemakeLine, input: HTMLInputElement, button: HTMLButtonElement): Promise<void> {
  const amount = numberIn(input);
  if (amount === null) {
    input.focus();
    toast(tab.root, '금액을 넣어 주세요');
    return;
  }
  button.disabled = true;
  try {
    await request('POST', REMAKE_API, { order_id: line.order_id, cycle_id: line.cycle_id, amount });
  } catch (error) {
    toast(tab.root, (error as RequestFailed).message);
    button.disabled = false;
    return;
  }
  toast(tab.root, '재시공 금액을 정했습니다');
  await reload(tab);
}

function amountInput({ decided, amount }: RemakeLine): HTMLInputElement {
  const input = make('input');
  input.type = 'text';
  input.inputMode = 'numeric';
  input.placeholder = '금액';
  input.setAttribute('aria-label', '재시공 방문 시공비');
  if (decided) input.value = String(amount || 0);
  groupDigits(input);
  return input;
}

/** 시공비 칸에 넣는 금액 칸과 단추. 마감한 달에는 금액만, 다른 줄에서 정할 때는 안내만 보인다. */
export function remakeMoney(tab: Tab, day: string, line: RemakeLine): HTMLDivElement {
  const box = make('div', 's-ipp-rmk');
  if (isPaidElsewhere(line)) return add(box, smallText(`금액은 ${line.payer} 님 줄에서 정합니다`));
  if (!canWrite(tab, day)) return add(box, make('b', '', line.decided ? won(line.amount) : '—'));
  const input = amountInput(line);
  const button = textButton('s-ipp-rmk-btn', '정하기', () => { void decide(tab, line, input, button); });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') void decide(tab, line, input, button);
  });
  return add(box,
    add(make('div', 's-ipp-rmk-in'), input, make('span', '', '원')),
    add(make('div', 's-ipp-rmk-act'), button),
    smallText(line.decided ? '정한 금액을 합계에 넣었습니다' : '정하기 전에는 합계에 넣지 않습니다'));
}
