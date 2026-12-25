/** 고치기 칸에서 자수와 AS 금액을 넣고, 시공비를 드리지 않을 품목을 닫는다. */

import { askReason } from '../dialog';
import { add } from '../dom';
import { withCommas } from '../number-box';
import { request } from '../server';
import { toast } from '../toast';
import type { AsItem } from '../types';
import { readDecimal, readWon, shortDay, won } from '../words';
import { asLines, workersAt } from './find';
import { cardButton, fixRow, picker, saveOnce, snapshotOf, textBox, visitEntry } from './fix-kit';
import { priceFor } from './settings-cache';
import { hasUnits } from './types';
import type { Cell, Issue } from './types';

/** 이 품목에는 시공비를 드리지 않는 것으로 닫는다. */
export function dismissButton({ tab, kind, issue, done }: Cell): HTMLButtonElement {
  const text = '시공비 없음으로 확정했습니다';
  const known = hasUnits(issue);
  const button = cardButton('시공비 없음 확정', 'small', () => askReason(tab, {
    title: '시공비 없음으로 확정',
    context: [`${shortDay(issue.day)} · ${issue.item_name || '품목'} (주문 #${issue.order_id})`],
    okText: '확정',
    hint: '이 품목은 시공비를 드리지 않는 것으로 확정합니다. 품목 이름이나 자수가 바뀌면 다시 확인 필요로 올라옵니다.',
    run: async (reason) => {
      await request('POST', tab.urls.entries, {
        kind: 'DISMISS',
        work_date: issue.day,
        issue_kind: kind.code,
        order_id: issue.order_id,
        item_ref: issue.item_ref,
        snapshot: { item_name: issue.item_name, item_units: known ? issue.item_units : null },
        reason,
        ...(issue.worker ? { worker_name: issue.worker } : {}),
      });
      toast(tab.root, text);
      done(text, { reloads: true });
    },
  }));
  if (!known) {
    button.disabled = true;
    button.title = '자수를 알 수 없어 지금은 확정할 수 없습니다.';
  }
  return button;
}

function unitsEntry(issue: Issue, worker: string, units: string | number, rate: number): object {
  return {
    kind: 'OVERRIDE',
    work_date: issue.day,
    worker_name: worker,
    override_target: 'ITEM',
    override_mode: 'RATE_UNITS',
    order_id: issue.order_id,
    item_ref: issue.item_ref,
    override_units: units,
    override_rate: rate,
    snapshot: snapshotOf(issue),
    reason: `확인 필요 화면에서 자수 0을 ${units}자로 넣음`,
  };
}

/** 자수가 0 인 품목에 단가와 자수를 넣는다. 여럿이 시공했으면 한 분씩 차례로 넣는다. */
export function fillUnits(cell: Cell): void {
  const { tab, issue, side, done } = cell;
  const workers = issue.worker ? [issue.worker] : workersAt(tab, issue);
  const rates = Object.entries(priceFor(tab, issue.day).rates ?? {});
  const rate = picker('1자 단가 고르기', '1자 단가 고르기', rates.map(([name, price]) => ({ value: String(price), text: `${name} · ${won(price)}원` })));
  const box = textBox('자수 넣기', workers.length > 1 ? '한 분 자수 (예: 2.4)' : '자수 (예: 2.4)', 'decimal');
  const save = async (): Promise<void> => {
    const units = readDecimal(box.value);
    if (units === null || !(Number(units) > 0)) throw new Error('자수를 0보다 큰 숫자로 적어 주세요.');
    if (!rate.value) throw new Error('1자 단가를 골라 주세요.');
    if (!workers.length) throw new Error('누가 시공했는지 찾지 못했습니다. 위의 거르기를 풀고 다시 열어 주세요.');
    for (const worker of workers) await request('POST', tab.urls.entries, unitsEntry(issue, worker, units, Number(rate.value)));
    done(`자수 ${units}자를 넣었습니다 · 합계에 들어갑니다`);
  };
  add(side, fixRow(rate), fixRow(box, cardButton('자수 넣기', 'main', () => void saveOnce(side, save))), fixRow(dismissButton(cell)));
}

/** AS 금액 칸과 고른 항목이 같으면 항목으로, 다르면 적은 금액으로 정한다. */
function decidedAmount(item: AsItem | undefined, text: string): { as_item_key: string } | { amount: number } {
  const amount = readWon(text);
  if (item && amount === Number(item.amount)) return { as_item_key: item.key };
  if (amount === null) throw new Error('AS 항목을 고르거나 금액을 넣어 주세요.');
  if (Number.isNaN(amount)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
  return { amount };
}

/** AS 에 실제로 간 기사님과 금액을 정한다. */
export function fixVisit({ tab, issue, side, done }: Cell): void {
  const items = priceFor(tab, issue.day).as_items ?? [];
  const scheduled = asLines(tab, issue).pop()?.slot_worker || '';
  const picked = picker('AS 항목 고르기', 'AS 항목 고르기', items.map(({ label, amount }, i) => ({ value: String(i), text: `${label} · ${won(amount)}원` })));
  const amount = textBox('AS 금액 직접 넣기', '또는 금액(원)', 'numeric');
  const who = textBox('실제로 간 기사님', '실제로 간 기사님');
  who.value = issue.worker || scheduled;
  const pickedItem = (): AsItem | undefined => picked.value ? items[Number(picked.value)] : undefined;
  picked.addEventListener('change', () => { amount.value = withCommas(pickedItem()?.amount); });

  const save = (decide: () => { decided: object; text: string }): void => void saveOnce(side, async () => {
    const worker = who.value.trim();
    if (!worker) throw new Error('실제로 간 기사님 이름을 적어 주세요.');
    const { decided, text } = decide();
    const visit = { day: issue.day, orderId: issue.order_id, worker, slot: scheduled || issue.worker || '', entryId: issue.entry_id };
    await request('POST', tab.urls.entries, visitEntry(visit, decided));
    done(text);
  });
  const absent = cardButton('안 갔음', 'plain', () => save(() => (
    { decided: { absent: true, amount: 0 }, text: '안 갔음으로 정했습니다 · 0원이고 운임도 붙지 않습니다' })));
  const decide = cardButton('금액 정하기', 'main', () => save(() => {
    const decided = decidedAmount(pickedItem(), amount.value);
    const paid = 'amount' in decided ? decided.amount : pickedItem()?.amount;
    return { decided, text: `고쳤습니다 · 금액 ${won(paid)}원이 시공비에 들어갑니다` };
  }));
  add(side, fixRow(picked), fixRow(who, absent), fixRow(amount, decide));
}
