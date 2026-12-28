/** 내역 표에서 AS 방문 줄의 제품 칸. 줄 상태와 무상 · 유상을 보이고, 시공자 직접 처리 표시를 켜고 끈다. */

import { add, chip, make } from '../dom';
import type { Child, ChipTone } from '../dom';
import type { AsLine } from '../line-types';
import { reload } from '../load';
import { request } from '../server';
import type { RequestFailed } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import { won } from '../words';
import { editedNote } from './edited';
import { smallText, textButton } from './small-table';

const BILLING: Readonly<Record<string, readonly [text: string, tone: ChipTone, title: string]>> = {
  free: ['무상 AS', 'ok', '고객에게 돈을 받지 않는 AS 입니다.'],
  paid: ['유상 AS', 'org', '고객에게 돈을 받는 AS 입니다.'],
  undecided: ['무상/유상 미정', 'warn', 'AS 탭에서 아직 무상인지 유상인지 정하지 않았습니다.'],
};

/** 칩 사이를 띄운 한 줄. */
export function chipRow(chips: readonly Child[]): HTMLDivElement {
  return add(make('div', 's-ipp-chiprow'), ...chips.filter(Boolean).flatMap((one) => [one, ' ']));
}

function stateChip({ fault_own: isOwnFault, absent, salaried, confirmed }: AsLine): HTMLElement {
  if (isOwnFault) return chip('시공자 직접 처리 · 0원', 'bad', '시공한 기사님 잘못이라 직접 다시 간 AS 는 시공비 없이 닫습니다. 운임에는 듭니다.');
  if (absent) return chip('안 갔음 · 0원', 'org');
  if (!confirmed) return chip('기사님 확인 전', 'warn');
  if (salaried) return chip('월급 기사님 · 0원', 'teal', 'AS 전담 기사님은 월급을 받아 AS 방문비를 0원으로 닫습니다. 운임에는 듭니다.');
  return chip('확인함', 'ok');
}

function billingChips({ billing, customer_amount: amount }: AsLine): HTMLElement[] {
  const known = BILLING[billing ?? ''];
  if (!known) return [];
  const chips = [chip(...known)];
  if (billing === 'paid' && amount) chips.push(chip(`고객 금액 ${won(amount)}원`, 'info'));
  return chips;
}

/** 시공자 직접 처리 표시를 켜고 끈다. 잘못한 기사님이 직접 다시 간 줄은 서버가 0원으로 닫으므로 화면을 다시 받는다. */
function faultButton(tab: Tab, { order_id: orderId, cycle_id: cycleId, installer_fault: isFault }: AsLine): HTMLButtonElement {
  const button = textButton('s-ipp-addbtn s-ipp-undo', isFault ? '시공자 직접 처리 풀기' : '시공자 직접 처리', async () => {
    button.disabled = true;
    try {
      await request('POST', `/api/orders/${encodeURIComponent(String(orderId))}/as/fault`, { cycle_id: cycleId, value: !isFault });
    } catch (error) {
      button.disabled = false;
      toast(tab.root, (error as RequestFailed).message);
      return;
    }
    await reload(tab);
  });
  button.setAttribute('aria-pressed', isFault ? 'true' : 'false');
  button.title = isFault ? '시공자 직접 처리 표시를 풉니다.'
    : '시공한 기사님 잘못으로 생긴 AS 라고 표시합니다. 시공한 기사님이 직접 다시 갔으면 0원으로 닫힙니다.';
  return button;
}

/** 시공자 직접 처리로 표시한 건인지와 그 표시를 바꾸는 단추. 둘 다 없으면 null 이다. */
function faultRow(tab: Tab, day: string, line: AsLine): HTMLElement | null {
  const mark = line.installer_fault && !line.fault_own
    ? chip('시공자 직접 처리 건', 'bad', '시공한 기사님 잘못으로 생겨 직접 처리하기로 한 AS 건입니다. 다른 기사님이 대신 갔으면 시공비를 드립니다.') : null;
  const button = line.cycle_id && canWrite(tab, day) ? faultButton(tab, line) : null;
  return mark || button ? add(make('div', 's-ipp-pickrow'), mark, button) : null;
}

export function asProductCell(tab: Tab, day: string, line: AsLine): HTMLTableCellElement {
  const { absent, as_content: content, checks = [], record, salaried, slot_worker: slot } = line;
  return add(make('td'),
    chipRow([chip('AS 방문', 'asv'), stateChip(line), ...billingChips(line)]),
    checks.length > 0 && chipRow(checks.map((reason) => chip(reason, salaried ? 'vio' : 'warn'))),
    content ? make('div', 's-ipp-small s-ipp-ascontent', `AS 내용 ${content}`) : null,
    slot ? smallText(`슬롯 담당 ${slot}`) : null,
    editedNote([{ record, what: absent ? '안 갔음 확정' : 'AS 확정' }]),
    faultRow(tab, day, line));
}
