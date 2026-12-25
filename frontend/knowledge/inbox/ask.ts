/**
 * 한 장에 질문 하나. 서버가 카드마다 내려 주는 card.ask 가 있으면 "질문 한 줄 + [예] [아니요] [모르겠음]" 으로 그리고, 없는 카드는
 * 예전 단추 줄(actions) 그대로 그린다.
 *
 * - [예] 는 있는 길 그대로: data-ds-act apply(승인) 또는 pick(ask.yes.pick). [고치기] 로 글 칸을 열면 [예] 가 '고친 글로 저장'.
 * - [아니요] 는 거절 칸(data-ds-reject-box)을 연다. 고를 곳이 있으면(ask.chain) 먼저 "그러면 「B」와는 맞습니까?" 를 차례로 묻고,
 *   끝까지 아니요일 때만 거절 칸이 열린다. 고를 곳이 하나인 카드의 [예] 는 "「B」에도 해당합니까?" 를 한 번 더 묻는다
 *   (예=both · 아니요=this). 되묻기는 화면에서만 넘기고 마지막 한 번만 /pick 으로 보낸다(중간에 나가면 아무것도 안 보낸다).
 * - [모르겠음] 은 POST …/<번호>/unsure 뒤 그 카드를 '모르겠다고 한 것' 접힌 줄(맨 뒤)로 옮긴다. 서버에 남는다(창을 닫아도).
 * - 폰: 연결 카드는 [예] 없이 [아니요] [모르겠음] [PC에서 보기]만.
 */

import { el, postJson } from '../shell/dom';
import { actionLabel, actionsFor, type Buttons } from '../shell/review-view';
import { noBox, rejectBox } from './ask-reject';
import { btn, editPart, fillRow, questionText, unsureButton } from './ask-row';
import { button, RECHECK } from './kit';
import type { Ask, InboxCard, InboxChange, InboxCtx, InboxHooks } from './types';

/** create 가 본체에서 받는 것. defer 에는 카드 상자의 data-card-id 글자를 그대로 넘긴다. */
export interface AskDeps {
  urls: Pick<InboxHooks['urls'], 'proposals'>;
  defer(cardId: number | string): void;
  reload(): Promise<unknown>;
}

/** 승인 · 거절 부품에서 빌려 쓰는 것. */
export interface AskApi {
  sendReject(box: HTMLElement, prop: InboxChange, button: HTMLElement): unknown;
  propStatus(box: HTMLElement, text: string | null, kind?: string): void;
}

const EDIT_YES = '고친 글로 저장';
const asks: Record<string, Ask | null> = {};  // 제안 번호 → ask (누를 때 다시 찾는다)
const marked: Record<string, boolean> = {};  // 이 화면에서 [모르겠음]을 누른 카드 번호(서버 표시가 돌아오기 전에도 같은 접힌 줄 이름)

/** 질문이 없는 카드의 결정 단추 줄 — PC 판정(actionsFor(prop, false)). */
export function actions(prop: InboxChange, c: InboxCtx): HTMLDivElement {
  const allowed: Buttons = actionsFor(prop, false);
  const bar = el('div', { cls: 'f-actions' });
  if (allowed.apply) bar.appendChild(button(actionLabel(c.actions, 'apply'), 'apply', 'f-btn-primary', 'tick'));
  if (allowed.edit) bar.appendChild(button(actionLabel(c.actions, 'edit_apply'), 'edit', '', 'edit'));
  if (allowed.reject) bar.appendChild(button(actionLabel(c.actions, 'reject'), 'reject', 'f-btn-minimal', 'cross'));
  if (allowed.later) bar.appendChild(button('보류', 'later', 'f-btn-minimal', 'time'));
  const wrap = el('div', { cls: 'f-col', children: [bar] });
  if (allowed.reject) wrap.appendChild(rejectBox(c, prop));
  return wrap;
}

export function askOf(prop: InboxChange & { ask?: Ask }, card?: InboxCard | null): Ask | null {
  const ask = (card && card.ask) || (prop && prop.ask) || null;
  return ask && ask.question ? ask : null;
}

/** 서버가 '모르겠음'으로 표시한 카드(card.unsure 또는 gates.decision.pick). */
export function isUnsure(card: (InboxCard & { unsure?: boolean }) | null | undefined): boolean {
  const main = card && card.main;
  const gates = main && (main.gates as unknown as { decision?: { pick?: string } } | undefined);
  return !!(card && (marked[card.id] || card.unsure === true || (gates && gates.decision && gates.decision.pick === 'unsure')));
}

/** 서버가 모르겠다고 한 카드는 접은 줄로 — deferred(카드 번호 → true)에 넣는다. */
export function syncUnsure(cards: InboxCard[] | null | undefined, deferred: Record<string, unknown>): void {
  (cards || []).forEach(function (card) { if (isUnsure(card)) deferred[card.id] = true; });
}

export function laterTitle(cards: InboxCard[], deferred: Record<string, unknown>): string {
  const held = cards.filter(function (card) { return deferred[card.id]; });
  return (held.length && held.every(isUnsure) ? '모르겠다고 한 것 ' : '보류한 항목 ') + held.length + '건';
}

/** 질문 한 줄(단계가 바뀌면 글만 바뀐다). */
export function question(prop: InboxChange, ask: Ask): HTMLParagraphElement {
  asks[prop.id] = ask;
  return el('p', { cls: 'f-h6 fb-ask-q', text: ask.question, attrs: { 'data-ds-ask-q': '1' } });
}

/** 결정 줄 — 단추 줄 · 거절 칸 · (고치기). ask 가 있는 PC 카드 몫. */
export function block(prop: InboxChange, card: InboxCard | null, _c?: InboxCtx): HTMLDivElement {
  const ask = askOf(prop, card)!;
  asks[prop.id] = ask;
  const wrap = el('div', { cls: 'f-col fb-ask', attrs: { 'data-ds-ask': '1' } });
  const edit = editPart(prop, ask);
  if (edit) wrap.appendChild(edit);
  const row = el('div', { cls: 'f-actions fb-ask-row', attrs: { 'data-ds-ask-row': '1' } });
  fillRow(row, prop, ask, 'start');
  wrap.appendChild(row);
  wrap.appendChild(noBox(prop, ask));
  return wrap;
}

/** 폰 연결 카드 — 질문 + [아니요] [모르겠음] [PC에서 보기](다시 보기 카드는 아니요도 없다 — PC 에서만 정한다). */
export function phone(prop: InboxChange, card: InboxCard | null, _c?: InboxCtx): HTMLDivElement {
  const ask = askOf(prop, card)!;
  const wrap = el('div', { cls: 'f-col fb-ask', attrs: { 'data-ds-ask': '1' } });
  wrap.appendChild(question(prop, ask));
  const row = el('div', { cls: 'f-actions fb-ask-row', attrs: { 'data-ds-ask-row': '1' } });
  if (prop.action !== RECHECK && actionsFor(prop, false).reject) row.appendChild(btn('아니요', 'reject', 'f-btn-outlined', 'cross'));
  const unsure = unsureButton(ask);
  if (unsure) row.appendChild(unsure);
  row.appendChild(btn('PC에서 보기', 'ask-pc', 'f-btn-minimal', 'time'));
  wrap.appendChild(row);
  if (prop.action !== RECHECK) wrap.appendChild(noBox(prop, ask));
  return wrap;
}

async function sendUnsure(deps: AskDeps, api: AskApi, box: HTMLElement, prop: InboxChange): Promise<void> {
  const res = await postJson(deps.urls.proposals + '/' + prop.id + '/unsure', {});
  if (!res.ok) { api.propStatus(box, res.error, 'error'); return; }
  const card = box.closest('[data-card-id]');
  if (card) { marked[card.getAttribute('data-card-id')!] = true; deps.defer(card.getAttribute('data-card-id')!); }
  await deps.reload();
}

/** 글 칸을 열고 닫는다. 열려 있는 동안 [예] 는 '고친 글로 저장'. */
function toggleEdit(box: HTMLElement, pressed: HTMLElement): void {
  const input = box.querySelector<HTMLTextAreaElement>('[data-ds-edit="text"]');
  const yes = box.querySelector('[data-ds-ask-yes]');
  if (!input) return;
  input.hidden = !input.hidden;
  const open = !input.hidden;
  if (!open) input.value = input.getAttribute('data-ds-orig') || '';
  pressed.setAttribute('aria-expanded', open ? 'true' : 'false');
  if (yes) relabel(yes, open);
  if (open) input.focus();
}

/** 단추의 글만 바꾼다(아이콘은 그대로). */
function relabel(yes: Element, open: boolean): void {
  if (!yes.hasAttribute('data-ds-label')) yes.setAttribute('data-ds-label', yes.textContent!);
  const tail = yes.childNodes[yes.childNodes.length - 1];
  if (tail && tail.nodeType === 3) (tail as Text).data = open ? EDIT_YES : yes.getAttribute('data-ds-label')!;
}

/** 되묻기 한 단계 — 질문 글과 단추 줄을 바꾼다. */
function goStep(pressed: HTMLElement, box: HTMLElement, prop: InboxChange): void {
  const step = pressed.getAttribute('data-step')!;
  const ask = asks[prop.id];
  const q = box.querySelector('[data-ds-ask-q]');
  const row = box.querySelector<HTMLElement>('[data-ds-ask-row]');
  if (ask && q && row) { q.textContent = questionText(ask, step); fillRow(row, prop, ask, step); }
}

/** 까닭 문장 단추 — 그 문장을 한 줄로 넣고 바로 거절한다. */
function sendReason(api: AskApi, pressed: HTMLElement, box: HTMLElement, prop: InboxChange): void {
  const rbox = pressed.closest('[data-ds-reject-box]')!;
  rbox.querySelector<HTMLInputElement>('[data-ds-reject-note]')!.value = pressed.getAttribute('data-reason')!;
  api.sendReject(box, prop, pressed);
}

/** 누름을 받는 것. onAct 는 받았으면 true. */
export function create(deps: AskDeps, api: AskApi) {
  return { onAct: function (act: string, pressed: HTMLElement, box: HTMLElement, prop: InboxChange): boolean {
    if (act === 'ask-step') {
      goStep(pressed, box, prop);
    } else if (act === 'ask-reason') {
      sendReason(api, pressed, box, prop);
    } else if (act === 'ask-pc') {
      const holder = box.closest('[data-card-id]');
      if (holder) deps.defer(holder.getAttribute('data-card-id')!);
    } else if (act === 'ask-unsure') {
      void sendUnsure(deps, api, box, prop);
    } else if (act === 'ask-edit') {
      toggleEdit(box, pressed);
    } else {
      return false;
    }
    return true;
  } };
}
