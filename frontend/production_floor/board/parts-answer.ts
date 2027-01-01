/** 저장한 답을 카드 · 확인 창 · 알림 글에 옮긴다. */

import { reasonText } from '../../shell/api';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { hooks, type Mark, near, type Pending, type ReadyFactory, words } from '../lib/links';
import { applyMark, type Block, setBlock } from './parts-cards';
import { type Card, findCard, others } from './parts-others';
import { answered, OFFLINE, type Reply, SLOW } from './parts-request';
import { closeModal, setBusy } from './parts-window';

interface Skipped {
  order_id: number;
  drawing_key: string;
  mark?: Mark;
  error?: string;
}

interface Saved {
  mark?: Mark;
  applied?: Mark[];
  skipped?: Skipped[];
  code?: string;
  final?: boolean;
  gave?: { self?: boolean; to: { name: string } };
  notice?: string;
  order_ready?: boolean;
  date_ready?: { order_id: number; date: string } | null;
  factory_ready?: ReadyFactory;
  /** 여러 장이면 주문 번호들, 한 장이면 시작됐는지. */
  run_started?: number[] | boolean;
  run_cancelled?: boolean;
}

export interface SavedBody {
  success?: boolean;
  data?: Saved;
  error?: string;
  message?: string;
}

interface Done {
  text: string;
  bad: boolean;
}

/** 저장됐는지 답을 받지 못한 일. */
const unsure = new WeakSet<Pending>();

/** 이렇게 거절되면 그 주문의 카드를 바로 다시 받는다. */
const STOP_CODES = ['HOLD_ACTIVE', 'DRAWING_REVISING', 'NOT_IN_PRODUCTION', 'CANCEL_NOTICE_STALE'];

export function setStatus(text: string, bad: boolean): void {
  const box = root.querySelector<HTMLElement>('[data-foms-home-status]');
  if (!box) return;
  // 띄우기 전에 영어로 바꾼다. 알림 자리를 잡는 쪽이 적힌 글을 기억해 견준다.
  box.textContent = words()?.text?.(text) ?? text;
  box.classList.toggle('is-bad', bad);
  near()?.(box);
}

const firstOf = (job: Pending): Card => job.cards[0] as Card;

/** 카드가 아니라 주문의 제작 완료를 저장하는 일인지. */
const isFinish = (job: Pending): boolean => job.action === 'complete' || job.action === 'factory';

function skippedText(skipped: Skipped[]): string {
  if (skipped.length === 1) return `1장은 ${reasonText(skipped[0]?.error) || '그사이 다른 사람이 바꿨어요'}`;
  return skipped.length ? `${skipped.length}장은 그사이 다른 사람이 바꿨어요` : '';
}

/** 답이 끊겨 다시 눌렀으면(again) 앞서 처리된 장도 센다. */
function applyBulk({ applied, skipped }: Saved, again: boolean): Done {
  const saved = applied ?? [];
  const missed = skipped ?? [];
  for (const mark of saved) findCard(mark.order_id, mark.drawing_key).forEach((card) => applyMark(card, mark));
  for (const { order_id, drawing_key, mark } of missed) findCard(order_id, drawing_key).forEach((card) => applyMark(card, mark));
  const changed = saved.filter((mark) => mark.changed || again).length;
  const text = changed ? `${changed}장 ${others.basic.toward} 했어요` : '';
  return { text: [text, skippedText(missed)].filter(Boolean).join(' · '), bad: missed.length > 0 };
}

/** 누른 단추의 말을 그대로 써서 알린다. */
function doneText({ action, run = '' }: Pending, finished: boolean): string {
  if (finished) return '제작 완료했어요 — 시공 대기로 넘어갔어요';
  if (action === 'factory' || /(완료|시작|취소)$/.test(run)) return `${run}했어요`;
  if (/ 같이 작업$/.test(run)) return `${run} 시작했어요`;
  if (action === 'basic') return `${others.basic.toward} 처리했어요`;
  return run === '담당 바꾸기' ? '담당 바꿨어요' : '저장했어요';
}

function startedIds({ run_started, mark }: Saved): (number | undefined)[] {
  if (Array.isArray(run_started)) return run_started;
  return run_started && mark ? [mark.order_id] : [];
}

/** 첫 카드를 시작하면 제작도 시작된다. 그 주문 카드의 '첫 카드' 표시를 떼고, 시작이 취소되면 다시 붙인다. */
function markStart(data: Saved): string {
  const ids = startedIds(data);
  for (const id of ids) findCard(id).forEach((card) => card.removeAttribute('data-pp-first'));
  if (data.run_cancelled && data.mark) findCard(data.mark.order_id).forEach((card) => card.setAttribute('data-pp-first', '1'));
  if (ids.length) return ' · 제작 시작도 같이 됐어요';
  return data.run_cancelled ? ' · 제작 시작도 같이 취소됐어요' : '';
}

function applySaved(job: Pending, data: Saved): Done {
  const finished = job.action === 'complete' || (job.action === 'factory' && Boolean(data.final));
  const done = job.action === 'bulk' ? applyBulk(data, unsure.has(job)) : { text: doneText(job, finished), bad: false };
  if (data.gave && !data.gave.self) done.text = `${data.gave.to.name}에게 줬어요`;
  if (finished) findCard(attr(firstOf(job), 'data-order-id')).forEach((card) => setBlock(card, others.cfg.done_block as Block | undefined));
  if (isFinish(job)) return done;
  if (job.action !== 'bulk') job.cards.forEach((card) => applyMark(card, data.mark));
  done.text += hooks()?.flowWrote?.(job.action, job.cards, data) ?? '';
  done.text += markStart(data);
  return done;
}

/** 검수의 마지막 장이었으면 같은 창에서 이어 제작 완료를 묻는다. 물었으면 true 다. */
function askFinish(job: Pending, data: Saved): boolean {
  const factory = data.factory_ready;
  const ready = data.order_ready || factory || (data.date_ready && job.date);
  // 마지막 장 창에서 [검수 완료]만 골랐으면 다시 묻지 않는다.
  if (!ready || job.action === 'bulk' || (job.offered && !job.finish)) return false;
  const card = firstOf(job);
  job.action = factory ? 'factory' : 'complete';
  job.factory = factory ? factory.factory : null;
  job.run = factory ? `${factory.label} 제작 완료` : '제작 완료';
  // 파트가 섞인 화면에는 주문의 카드가 다 있지 않아 세지 않는다.
  const here = attr(card, 'data-part') ? 0 : findCard(attr(card, 'data-order-id')).length;
  others.modal.complete(card, factory ?? (here || attr(card, 'data-of')), job);
  return true;
}

/** 답이 끊겼다가 다시 눌러 저장됐으면 그사이 바뀐 다른 카드까지 새로 받는다. */
function reload(job: Pending): void {
  if (unsure.delete(job)) hooks()?.syncTick?.(true);
}

function accept(job: Pending, data: Saved): void {
  const wasFinish = isFinish(job);
  const done = applySaved(job, data);
  document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail: { action: job.action, data } }));
  setBusy(false);
  if (askFinish(job, data)) {
    setStatus(done.text, false);
    reload(job);
    return;
  }
  closeModal();
  reload(job);
  setStatus(done.text + (job.finish && !wasFinish ? ' · 제작 완료는 못 했어요' : ''), done.bad);
  if (data.notice) others.crew?.notice(firstOf(job), data.notice);
}

/** 그사이 바뀌었거나 할 수 없는 일이라 서버가 거절했다. 카드를 서버의 모습으로 고치고 까닭을 창에 적는다. */
function refuse(job: Pending, { mark, code = '' }: Saved, text: string): void {
  const { modal } = others;
  if (job.action !== 'bulk' && !isFinish(job)) applyMark(firstOf(job), mark);
  if (STOP_CODES.includes(code)) hooks()?.syncTick?.(true);
  if (modal.staleCancel?.(job, code, text)) return;
  modal.lost(text, modal.nowLine(mark));
}

export function takeAnswer(job: Pending, reply: Reply<SavedBody>): void {
  const { ok, kind, status, message, data: answer } = reply;
  const { modal } = others;
  const body = answer ?? {};
  const data = body.data ?? {};
  if (ok && body.success === true) {
    accept(job, data);
    return;
  }
  setBusy(false);
  if (!answered(reply)) unsure.add(job);
  const text = reasonText(body.error) || body.message || message || OFFLINE;
  if (kind === 'timeout') modal.error(SLOW);
  else if (status === 0 || kind === 'network') modal.error(OFFLINE);
  else if (status === 409 || status === 403) refuse(job, data, text);
  else modal.error(text);
}
