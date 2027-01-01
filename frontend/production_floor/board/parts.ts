/** 도면 카드의 단추를 누르면 확인 창을 열고, 창에서 누른 대로 저장한다. */

import { offer } from '../../shell/hub';
import { root } from '../lib/home';
import type { Cards, Pending } from '../lib/links';
import type { Asked } from './cancel';
import { type SavedBody, takeAnswer } from './parts-answer';
import { applyMark, renderAct, setBlock } from './parts-cards';
import { bulkable } from './parts-counts';
import { type Card, findCard, findOthers, others } from './parts-others';
import { post, requestFor } from './parts-request';
import { closeModal, openModal, pending, setBusy } from './parts-window';

/** 취소 안내를 묻는 동안 눌렀으면 바로 저장하는 중이라고 보이고, 답이 온 뒤 이어서 저장한다. */
function waitForNotice(job: Pending): void {
  const asked = job.cancel as Asked | undefined;
  if (!asked?.waiting) return;
  asked.go = send;
  setBusy(true);
}

function send(): void {
  const job = pending;
  if (!job || job.busy || !job.action) return;
  if (job.locked) {
    waitForNotice(job);
    return;
  }
  if (job.next) {
    openModal(job.next, job.cards, null, job.target);
    return;
  }
  const request = requestFor(job);
  setBusy(true);
  void post<SavedBody>(request).then((answer) => takeAnswer(job, answer));
}

/** 할 일을 고르는 단추. 다음 창을 열었으면 true 다. 아니면 고른 대로 바로 저장하게 둔다. */
function choose(target: Element, job: Pending): boolean {
  const choice = target.closest('[data-pp-choice]');
  if (!choice) return false;
  const action = choice.getAttribute('data-pp-choice') ?? '';
  const seat = choice.getAttribute('data-pp-target');
  if (choice.hasAttribute('data-pp-next')) {
    openModal(action, job.cards, choice, seat);
    return true;
  }
  job.action = action;
  job.run = choice.textContent ?? '';
  job.target = seat === null ? null : Number(seat);
  return false;
}

/** 사람을 고르는 단추. 고르면 [실행]이 열린다. */
function choosePerson(target: Element, job: Pending): boolean {
  const person = target.closest('[data-pp-who]');
  if (!person) return false;
  job[person.hasAttribute('data-pp-give') ? 'to' : 'target'] = Number(person.getAttribute('data-pp-who'));
  job.locked = false;
  others.modal.pick(person);
  return true;
}

function openFor(button: Element): void {
  const { board, mine } = others;
  const action = button.getAttribute('data-pp-act') ?? '';
  if (action === 'bulk') {
    openModal('bulk', board.cardsOf(board.paneOf(button) as HTMLElement).filter(bulkable), button);
    return;
  }
  openModal(action === 'held' && mine ? 'takeover' : action, [button.closest('[data-pp-card], [data-pp-away]') as Card], button);
}

function onClick(event: Event, box: HTMLElement): void {
  const target = event.target as Element;
  if (target === box || target.closest('[data-pp-modal-close]')) {
    closeModal();
    return;
  }
  const job = pending;
  if (job && !job.busy && (choose(target, job) || choosePerson(target, job))) return;
  if (target.closest('[data-pp-modal-run]')) {
    send();
    return;
  }
  const button = target.closest('[data-pp-act]');
  if (button && !box.contains(button)) openFor(button);
}

/** 확인 창에 걸려 있거나 말풍선이 열린 카드는 받아 온 표시로 고치지 않는다. */
const held = (card: Card): boolean => Boolean(pending?.cards.includes(card) || others.claim?.busy(card));

export function startParts(): void {
  if (!findOthers()) return;
  const { box } = others;
  const cards: Cards = { apply: applyMark, find: findCard, held, render: renderAct, block: setBlock };
  if (box) {
    cards.onEscape = () => { if (pending && !box.hidden) closeModal(); };
    root.addEventListener('click', (event) => onClick(event, box));
  }
  offer('FomsPartsCards', cards, { forOldScripts: true });
}
