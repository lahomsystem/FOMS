/** 검수의 마지막 장을 끝내는 창에 [제작 완료도 같이]를 보이고, 고르면 이어서 제작 완료까지 누른다. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { crew, type FinishOffer, inspectPhotos, type Modal, modal, type Pending } from '../lib/links';
import { partOf } from './crew-view';
import { dayLabel, inspectCards, offerOf } from './finish-cards';

const LAST_SHEET = '마지막 도면이에요. 제작 완료하면 시공 대기로 넘어가요.';

export const dialog = root?.querySelector<HTMLElement>('[data-pp-modal]') ?? null;
/** 창 안의 [제작 완료도 같이]. */
export const bothButton = dialog?.querySelector<HTMLElement>('[data-pp-finish]') ?? null;

/** 지금 창에서 할 일. 창을 닫아도 다음 창이 열릴 때까지 남는다. */
export let pending: Pending | null = null;

/** 이 누름으로 그 주문의 검수가 모두 끝나는지. 화면에 없는 장이 있으면 알 수 없어 아니라고 본다. 정말 끝났는지는 서버가 정한다. */
function endsInspection(action: string, card: HTMLElement): boolean {
  if (partOf(card) !== 'inspect' || (action !== 'done' && action !== 'check')) return false;
  if (action === 'done' && crew()?.of(card).others_left) return false;
  const key = attr(card, 'data-key');
  const sheets = inspectCards(attr(card, 'data-order-id'));
  const ready = sheets.every((one) => !attr(one, 'data-pp-block') && (attr(one, 'data-key') === key || attr(one, 'data-state') === 'done'));
  return ready && new Set(sheets.map((one) => attr(one, 'data-key'))).size === (Number(attr(card, 'data-of')) || 1);
}

/** 날짜로 나눈 주문의 창 글. `12/16 제품 제작 완료할까요?` 처럼 묻는다. */
const daySheet = (day: string, message?: string) => ({ label: `${day} 제품`, message: message || `${day} 제품 도면이 모두 완료됐어요.` });

/** 카드의 [제작 완료]를 누르면 마지막 장 뒤에 묻는 창을 그대로 연다. */
function askFinish(card: HTMLElement, job: Pending): void {
  const offer: FinishOffer = offerOf(card);
  const { date, factory, run, sheets, label = '', message = '' } = offer;
  const day = date ? dayLabel(date) : '';
  job.date = date || null;
  job.action = !date && factory ? 'factory' : 'complete';
  if (!date) job.factory = factory || null;
  job.run = run || (day ? `${day} 제작 완료` : '제작 완료');
  const count = Number(sheets) || Number(attr(card, 'data-of')) || 1;
  const words = day ? daySheet(day, message) : { label, message };
  modal()?.complete(card, day || factory ? words : count, job);
}

/** 창이 열릴 때마다 부른다. */
export function offerFinish(job: Pending, action: string, card: HTMLElement): void {
  const isLast = Boolean(card) && endsInspection(action, card);
  pending = job;
  job.offered = isLast;
  job.finish = false;
  if (bothButton) bothButton.hidden = !isLast;
  if (isLast && dialog?.querySelector<HTMLElement>('[data-pp-modal-body]')?.hidden) modal()?.setText('[data-pp-modal-body]', LAST_SHEET);
  if (action === 'finish') askFinish(card, job);
  inspectPhotos()?.offer(job, action, card);
}

/** 제작 완료를 묻는 창에, 날짜로 나눈 주문의 글과 [제작 완료도 같이]를 고른 때의 이어 누르기를 더한다. */
export function extendComplete(modalWindow: Modal): void {
  const ask = modalWindow.complete;
  modalWindow.complete = (card, sheets, job) => {
    const isCount = typeof sheets !== 'object';
    const day = isCount && job.date ? dayLabel(String(job.date)) : '';
    if (day) job.run = `${day} 제작 완료`;
    ask(card, day ? daySheet(day) : sheets, job);
    if (!isCount || day || !job.finish) return;
    // 막 바뀐 창은 잘못 누르지 않게 잠깐 잠긴다. 이미 고른 일이라 바로 풀고 누른다.
    const run = modalWindow.runBtn();
    job.locked = false;
    run.removeAttribute('aria-disabled');
    run.click();
  };
}
