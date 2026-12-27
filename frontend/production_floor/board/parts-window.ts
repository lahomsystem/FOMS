/** 도면 카드의 확인 창을 열고 닫는다. 창이 열려 있는 동안 할 일은 `pending` 이 들고 있다. */

import { finish, type ModalPlan, type Pending } from '../lib/links';
import { asPart, type Card, others } from './parts-others';
import { requestFor } from './parts-request';

export let pending: Pending | null = null;

/** `give` 는 받을 사람을 고르는 창이고, `seat` 는 자리를 내주는 사람이다. */
function planOf(action: string, list: Card[], seat?: number | string | null): ModalPlan {
  const { give, modal } = others;
  if (action === 'bulk') return modal.bulkPlan(list);
  const card = list[0] as Card;
  return action === 'give' ? give?.plan(card, seat) as ModalPlan : modal.plan(action, card);
}

function noteOf(action: string, plan: ModalPlan, card: Card): string {
  // 여러 장 창과 남이 맡은 카드 창은 제목이 이미 말한다.
  return action === 'bulk' || action === 'held' || plan.note ? plan.note || '' : others.modal.ownerNote(card);
}

/** 창에서 [실행]을 누르면 보낼 일. 남이 맡은 카드 창은 창 안에서 골라야 정해진다. */
const WRITES: Record<string, string> = { held: '', give: 'takeover' };

export function openModal(action: string, list: Card[], opener: Element | null, seat?: number | string | null): void {
  const card = list[0];
  if (!list.length) return;
  const { give, modal } = others;
  const plan = planOf(action, list, seat);
  plan.note = noteOf(action, plan, card as Card);
  plan.body = modal.firstLine(action, list);
  const job: Pending = {
    action: WRITES[action] ?? action, cards: list, busy: false, run: plan.run, locked: Boolean(plan.locked), target: plan.target, next: plan.next,
  };
  pending = job;
  modal.open(plan, list.map((one) => modal.listItem(one, plan.line, plan.tone)), opener, card as Card);
  if (action === 'give' || plan.direct) asPart(card as Card, () => give?.load(job, card as Card, Boolean(plan.direct)));
  modal.cancelLine?.(job, plan, (act, target) => requestFor({ action: act, cards: list, target }).body);
  finish()?.offer(job, action, card as Card);
}

export function closeModal(): void {
  if (!pending || pending.busy) return;
  pending = null;
  others.modal.close();
}

export function setBusy(busy: boolean): void {
  const job = pending as Pending;
  job.busy = busy;
  others.modal.busy(busy, job.run);
}
