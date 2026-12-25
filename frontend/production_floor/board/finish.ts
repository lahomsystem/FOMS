/** 검수의 마지막 장에서 제작 완료까지 이어 하게 한다. */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { cfg, root } from '../lib/home';
import { board, type Finish, type FinishOffer, modal, type ReadyFactory } from '../lib/links';
import { dayLabel, drawFinishRow, setFinish } from './finish-cards';
import { runDate } from './finish-date';
import { bothButton, dialog, extendComplete, offerFinish, pending } from './finish-offer';

/** 저장한 뒤 서버가 알려 준, 이제 제작 완료할 수 있는 것. */
interface Ready {
  order_ready?: boolean;
  factory_ready?: ReadyFactory | null;
  date_ready?: { date?: string } | null;
}

/** 이 일을 하고 나면 단추를 뗀다. 검수 완료를 취소해도 이제 제작 완료할 수 없다. */
const ENDS_OFFER = ['complete', 'factory', 'undo'];

function offerFrom({ order_ready: order, factory_ready: factory }: Ready, day: string | null, card: Element): FinishOffer | null {
  if (day) return { date: day, run: `${dayLabel(day)} 제작 완료` };
  if (factory) return { ...factory, run: `${factory.label} 제작 완료` };
  return order ? { factory: null, run: '제작 완료', sheets: Number(attr(card, 'data-of')) || 1 } : null;
}

function onWritten(event: Event): void {
  const { action = '', data } = (event as CustomEvent<{ action?: string; data?: Ready } | null>).detail ?? {};
  const card = pending?.cards[0];
  const id = card ? attr(card, 'data-order-id') : '';
  if (!pending || !card || !id) return;
  if (ENDS_OFFER.includes(action)) {
    setFinish(id, null);
    return;
  }
  const ready = data ?? {};
  const day = (!ready.order_ready && !ready.factory_ready && ready.date_ready?.date) || null;
  // 이어서 묻는 창이 날짜 몫을 묻게 한다.
  pending.date = day;
  const next = offerFrom(ready, day, card);
  if (cfg.mode === 'part' && next) setFinish(id, next);
}

const runIn = (event: Event): Element | null => (event.target instanceof Element ? event.target.closest('[data-pp-modal-run]') : null);

/** 날짜 몫은 저장하는 길이 달라 도면 판이 누름을 받기 전에 가로챈다. */
function catchDate(event: Event): void {
  const run = runIn(event);
  if (!run || !runDate(run, pending)) return;
  event.preventDefault();
  event.stopPropagation();
}

/** 창의 두 실행 단추 가운데 무엇을 골랐는지 적어 둔다. */
function rememberChoice(event: Event): void {
  const run = runIn(event);
  if (run && pending && !pending.busy && !pending.locked) pending.finish = run === bothButton;
}

export function startFinish(): void {
  const modalWindow = modal();
  if (board()?.root !== root || !modalWindow || !dialog || !bothButton) return;
  document.addEventListener('foms:prod-parts-written', onWritten);
  stopWhenRemoved(root, [() => document.removeEventListener('foms:prod-parts-written', onWritten)]);
  dialog.addEventListener('click', catchDate, true);
  dialog.addEventListener('click', rememberChoice);
  extendComplete(modalWindow);
  offer<Finish>('FomsPartsFinish', { offer: offerFinish, row: drawFinishRow, set: setFinish });
}
