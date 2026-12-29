/** '왜 보류하나요?' 창. */
import { html, NOTHING, type Html } from '../../shell/html';
import { isPartner } from '../lib/server';
import type { OrderHold, Owner } from '../lib/types';
import { daysUntil, shortDay } from '../lib/words';
import { aboutOrder, allow, checkDay, field, line, memo, namesOf, options, picks, readCheckDay, readPicks, valueOf } from './fields';
import type { Sheet } from './sheet';

const OWN_WORDS = '직접 적기';

const keyOf = (owner: Owner): string => `${owner.kind}:${owner.id}`;

const chosen = (box: Element): string => box.querySelector<HTMLInputElement>('[name="hd-why"]:checked')?.value ?? '';

function reasons(order: OrderHold): Html {
  const choice = (text: string): Html => html`<label class="hd-r"><input type="radio" name="hd-why" value="${text}">${text}</label>`;
  return html`<fieldset class="hd-rs" aria-label="보류하는 까닭">${[...order.reasons.map((reason) => reason.text), OWN_WORDS].map(choice)}
    <input class="hd-etc" id="hd-etc" maxlength="60" aria-label="까닭 직접 적기" placeholder="까닭을 적어 주세요" hidden></fieldset>`;
}

/** 시공일이 남아 있을 때만 그린다. 미정으로 바꿀 수 없는 주문이면 그 까닭을 적는다. */
function construction({ construction: { date, can_clear: canClear, why_not_clear: whyNot }, stage }: OrderHold): Html {
  if (isPartner() || !date || daysUntil(date) < 0 || stage === 'AS') return NOTHING;
  const label = `시공일 ${shortDay(date)}`;
  if (!canClear) return html`<div class="hd-l" id="hd-c-row"><span class="hd-l__t">${label}</span><span class="hd-l__no">${whyNot}</span></div>`;
  return html`<div class="hd-l" id="hd-c-row"><label for="hd-c">${label}</label><select id="hd-c">${options([['keep', '그대로 두기'], ['clear', '미정으로 바꾸기']], 'keep')}</select></div>`;
}

function note(order: OrderHold, isSome: boolean, isEmpty: boolean): string {
  if (isEmpty) return '멈출 제품을 하나 이상 골라 주세요.';
  const text = isSome ? '나머지 제품은 그대로 진행하고, 늦음 경보도 그대로 뜹니다.'
    : isPartner() ? '늦음 경보를 멈추고 본사에 바로 알립니다.'
      : '늦음 경보가 멈춥니다. 다음 단계로 넘기려고 하면 보류 중이라고 알려 줍니다.';
  return order.stage === 'PRODUCTION' ? `${text} 공장에도 바로 알립니다.` : text;
}

/** 까닭을 고르면 그 까닭을 맡는 담당과 시공일을 함께 골라 준다. */
function choose(box: Element, order: OrderHold): void {
  const reason = order.reasons.find((one) => one.text === chosen(box));
  const owner = field<HTMLSelectElement>(box, 'hd-team');
  const date = field<HTMLSelectElement>(box, 'hd-c');
  if (reason && owner) owner.value = keyOf(reason.owner);
  if (reason && date) date.value = reason.clears_date ? 'clear' : 'keep';
  check(box, order);
  if (!reason) field(box, 'hd-etc')?.focus();
}

function check(box: Element, order: OrderHold): void {
  const count = readPicks(box, order.items).length;
  const isSome = order.items.length > 1 && count < order.items.length;
  const isEmpty = isSome && count === 0;
  const own = field(box, 'hd-etc');
  if (own) own.hidden = chosen(box) !== OWN_WORDS;
  // 제품 칸을 비우면 주문의 시공일을 물려받으므로, 일부만 멈출 때는 시공일을 건드리지 않는다.
  const row = field(box, 'hd-c-row');
  const date = field<HTMLSelectElement>(box, 'hd-c');
  if (row) row.hidden = isSome;
  if (date && isSome) date.value = 'keep';
  const words = field(box, 'hd-note');
  if (words) words.textContent = note(order, isSome, isEmpty);
  allow(box, !isEmpty && readCheckDay(box) !== '' && reasonOf(box) !== '');
}

const reasonOf = (box: Element): string => (chosen(box) === OWN_WORDS ? valueOf(box, 'hd-etc') : chosen(box));

export const holdSheet: Sheet = {
  title: () => '왜 보류하나요?',
  about: aboutOrder,
  body: (order) => html`${reasons(order)}${picks('멈출 제품', order.items, () => true)}
    ${line('hd-team', '확인 담당', html`<select id="hd-team">${options(order.owners.map((owner) => [keyOf(owner), owner.name] as const), order.reasons[0] ? keyOf(order.reasons[0].owner) : '')}</select>`)}
    ${checkDay(order.check_date)}${construction(order)}${memo('')}<p class="hd-note" id="hd-note"></p>`,
  foot: () => html`<button type="button" class="hd-go" data-press="ok" disabled>보류하기</button>`,
  check,
  onInput(box, order, target) {
    if (target.getAttribute('name') === 'hd-why') choose(box, order);
    else check(box, order);
  },
  read(box, order) {
    const items = readPicks(box, order.items);
    const isSome = items.length < order.items.length;
    const day = readCheckDay(box);
    const owner = order.owners.find((one) => keyOf(one) === valueOf(box, 'hd-team'));
    return {
      body: {
        reason: reasonOf(box), owner: owner && { kind: owner.kind, id: owner.id }, check_date: day, memo: valueOf(box, 'hd-memo'),
        construction: valueOf(box, 'hd-c') || 'keep', ...(isSome ? { items: items.map((item) => item.ref) } : {}),
      },
      words: `${isSome ? `${namesOf(items)}만 보류했습니다.` : '보류했습니다.'} ${shortDay(day)}에 다시 알려 드립니다.`,
    };
  },
};
