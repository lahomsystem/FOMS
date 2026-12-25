/** 'AS 줄 확인' 창. AS 에 실제로 간 기사님과 금액을 정한다. */

import { openDialog } from '../dialog';
import { add, make } from '../dom';
import { loadCatalog } from '../entries/catalog';
import { field, numberInput, textInput } from '../fields';
import type { VisitTarget } from '../parts';
import { request } from '../server';
import type { Tab } from '../state';
import type { AsItem } from '../types';
import { readWon, shortDay, won } from '../words';
import { option, visitEntry } from './fix-kit';

/** 이름 칸이 보여 줄 이름 목록의 id. */
const NAMES = 'foms-settle-ip-names';
/** AS 항목 대신 금액을 적겠다는 값. */
const OWN = 'own';

class VisitForm {
  private readonly worker: HTMLInputElement;
  private readonly item = make('select', 's-ip-in s-ip-in--text');
  private readonly amount = numberInput('');
  private readonly amountField = field('금액', this.amount, '원');

  constructor(private readonly tab: Tab, private readonly target: VisitTarget, private readonly items: readonly AsItem[]) {
    this.worker = textInput(target.worker || target.slot || '', '기사님 이름');
    this.worker.setAttribute('list', NAMES);
    add(this.item, ...items.map(({ label, amount }, i) => option(String(i), `${label} (${won(amount)}원)`)), option(OWN, '금액만 직접 적기'));
    this.item.value = items.length ? '0' : OWN;
    this.item.addEventListener('change', () => this.showAmount());
  }

  build(body: HTMLElement): void {
    const names = make('datalist');
    names.id = NAMES;
    add(names, ...this.tab.state.names.map((name) => {
      const node = make('option');
      node.value = name;
      return node;
    }));
    add(body, field('실제로 간 기사님', this.worker), names, field('AS 항목', this.item), this.amountField,
      make('p', 's-ip-hint', '가지 않았다면 [안 갔음]을 누르세요. 금액 0원으로 확정되고 운임도 붙지 않습니다.'));
    this.showAmount();
  }

  async save(): Promise<void> {
    const item = this.item.value === OWN ? undefined : this.items[Number(this.item.value)];
    await this.send(item ? { as_item_key: item.key } : { amount: this.typedAmount() });
  }

  async saveAbsent(): Promise<void> {
    await this.send({ absent: true, amount: 0 });
  }

  private showAmount(): void {
    this.amountField.hidden = this.item.value !== OWN;
  }

  private typedAmount(): number {
    const amount = readWon(this.amount.value);
    if (amount === null || Number.isNaN(amount)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
    return amount;
  }

  private async send(decided: object): Promise<void> {
    const worker = this.worker.value.trim();
    if (!worker) throw new Error('실제로 간 기사님 이름을 적어 주세요.');
    const { day, orderId, slot, entryId } = this.target;
    await request('POST', this.tab.urls.entries, visitEntry({ day, orderId, worker, slot: slot || '', entryId }, decided));
  }
}

/** 설정을 못 읽어도 금액은 직접 적을 수 있어 창은 연다. */
export async function confirmVisit(tab: Tab, target: VisitTarget): Promise<void> {
  const items = await loadCatalog(tab, target.day).then((catalog) => catalog.as_items, () => []);
  const form = new VisitForm(tab, target, items);
  openDialog(tab, {
    title: 'AS 줄 확인',
    context: [`${shortDay(target.day)} · 주문 #${target.orderId}${target.slot ? ` · 원래 ${target.slot}` : ''}`],
    okText: '확인 저장',
    altText: '안 갔음',
    build: (body) => form.build(body),
    onOk: () => form.save(),
    onAlt: () => form.saveAbsent(),
  });
}
