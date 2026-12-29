/** '보류를 풀까요?' 창. */
import { html, NOTHING, type Html } from '../../shell/html';
import { isPartner } from '../lib/server';
import type { Item, OrderHold } from '../lib/types';
import { daysUntil, holdText, shortDay, today } from '../lib/words';
import { aboutOrder, allow, field, heldItems, namesOf, picks, readPicks, valueOf } from './fields';
import type { Sheet } from './sheet';

const dateName = (): string => (isPartner() ? '희망 시공일' : '시공일');

const isPart = (order: OrderHold): boolean => order.hold?.scope === 'some';

/** 멈췄던 주문이 모두 풀리는지. 그러면 주문의 시공일을, 아니면 푸는 제품의 시공일을 정한다. */
const isWhole = (order: OrderHold, picked: readonly Item[]): boolean => !isPart(order) && picked.length === heldItems(order).length;

const firstDate = (order: OrderHold, picked: readonly Item[]): string => (
  (isWhole(order, picked) ? '' : picked[0]?.construction_date) || order.construction.date);

const dateLabel = (order: OrderHold, picked: readonly Item[]): string => (
  isWhole(order, picked) ? dateName() : `${namesOf(picked)} ${dateName()}`);

function dateRow(order: OrderHold): Html {
  if (!order.construction.can_set) return NOTHING;
  const held = heldItems(order);
  const min = isPartner() ? html` min="${today()}"` : NOTHING;
  return html`<div class="hd-l"><label for="hd-c">${dateLabel(order, held)}</label><input type="date" id="hd-c" value="${firstDate(order, held)}"${min}></div>`;
}

/** 시공일을 다시 봐야 하는 까닭. */
function warning(order: OrderHold): Html {
  const was = order.hold?.was_construction_date;
  if (was) return html`보류하기 전 시공일은 ${was.split(',').map((day) => shortDay(day.trim())).join(' · ')}이었습니다. `;
  const { date } = order.construction;
  if (!date) return NOTHING;
  const left = daysUntil(date);
  if (left < 0) return html`<span class="hd-late">시공일이 이미 지났습니다.</span> `;
  if (isPartner() || left > 7 || order.stage === 'CONSTRUCTION') return NOTHING;
  return html`<span class="hd-late">${left ? `시공일까지 ${left}일 남았습니다.` : '시공일이 오늘입니다.'}</span> `;
}

const stageName = (order: OrderHold): string => (isPartner() ? '멈췄던' : order.stage_name);

export const freeSheet: Sheet = {
  title: () => '보류를 풀까요?',
  about: aboutOrder,
  body(order) {
    const held = heldItems(order);
    return html`<div class="hd-dlg__now">${order.hold ? holdText(order.hold) : NOTHING}</div>${picks('풀 제품', held, () => true)}${dateRow(order)}
      <p class="hd-note">${warning(order)}풀면 ${isPart(order) ? '' : `${stageName(order)} 단계부터 이어서 하고, `}${order.stage_team}에 알립니다.</p>`;
  },
  foot: () => html`<button type="button" class="hd-t" data-press="more">더 기다리기</button><button type="button" class="hd-go" data-press="ok">보류 풀기</button>`,
  check(box, order) {
    const held = heldItems(order);
    const picked = readPicks(box, held);
    const date = field<HTMLInputElement>(box, 'hd-c');
    if (date && picked.length) {
      const label = date.closest('.hd-l')?.querySelector('label');
      if (label) label.textContent = dateLabel(order, picked);
      const isEdited = date.value !== date.defaultValue;
      const day = isEdited ? date.value : firstDate(order, picked);
      date.defaultValue = firstDate(order, picked);
      date.value = day;
    }
    // 날짜를 반만 적으면 칸의 값이 비어 '미정'과 구별되지 않는다.
    allow(box, (held.length < 2 || picked.length > 0) && !date?.validity?.badInput);
  },
  read(box, order) {
    const held = heldItems(order);
    const picked = readPicks(box, held);
    const left = held.filter((item) => !picked.includes(item));
    const date = field<HTMLInputElement>(box, 'hd-c');
    const isMoved = !!date && date.value !== date.defaultValue;
    const day = valueOf(box, 'hd-c');
    return {
      body: {
        ...(left.length ? { items: picked.map((item) => item.ref) } : {}),
        ...(isMoved ? { [isPartner() ? 'wish_date' : 'construction_date']: day } : {}),
      },
      words: wordsOf(order, picked, left, isMoved && day ? ` ${namesOf(picked)} ${dateName()}은 ${shortDay(day)}입니다.` : ''),
    };
  },
};

function wordsOf(order: OrderHold, picked: readonly Item[], left: readonly Item[], moved: string): string {
  if (left.length) return `${namesOf(picked)} 보류를 풀었습니다. ${namesOf(left)}만 계속 멈춥니다.`;
  return `보류를 풀었습니다.${isPart(order) ? moved : ` ${stageName(order)} 단계부터 이어서 합니다.`}`;
}
