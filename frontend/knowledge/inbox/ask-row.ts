/** 질문 카드의 결정 단추 줄 — 단계마다 다시 채우는 [예] [아니요] [모르겠음] 과 글 고치기. */

import { clear, el } from '../shell/dom';
import { actionsFor, editRows, type Buttons } from '../shell/review-view';
import { button, RECHECK } from './kit';
import type { Ask, InboxChange } from './types';

type Attrs = Record<string, string | null | undefined>;

const KEYS = { primary: 'f-btn-primary', plain: 'f-btn-outlined' };

export function btn(text: string, act: string, cls: string, icon?: string | null, attrs?: Attrs): HTMLButtonElement {
  const b = button(text, act, cls, icon);
  Object.keys(attrs || {}).forEach(function (key) {
    const value = attrs![key];
    if (value !== undefined && value !== null) b.setAttribute(key, value);
  });
  return b;
}

function pickBtn(text: string, pick: string, to: string | null, cls: string): HTMLButtonElement {
  return btn(text, 'pick', cls, 'tick', { 'data-pick': pick, 'data-pick-to': to });
}

/** 지금 단계(start · both · c0 c1 …)의 질문 글. */
export function questionText(ask: Ask, step: string): string | null {
  const chain = ask.chain || [];
  if (step === 'both') return '「' + chain[0]!.label + '」에도 해당합니까?';
  return /^c\d+$/.test(step) ? chain[Number(step.slice(1))]!.question : ask.question;
}

export function unsureButton(ask: Ask): HTMLButtonElement | null {
  return ask.unsure === false ? null : btn('모르겠음', 'ask-unsure', 'f-btn-minimal', 'time');
}

/** 고를 곳을 차례로 묻는 단계. */
function chainButtons(row: HTMLElement, chain: Ask['chain'], at: number): void {
  row.appendChild(pickBtn('예', 'other', chain[at]!.key, KEYS.primary));
  row.appendChild(at + 1 < chain.length ? btn('아니요', 'ask-step', KEYS.plain, 'cross', { 'data-step': 'c' + (at + 1) })
    : btn('아니요', 'reject', KEYS.plain, 'cross'));
}

function yesButton(ask: Ask): HTMLButtonElement {
  const chain = ask.chain || [];
  const yes: Partial<NonNullable<Ask['yes']>> = ask.yes || {};
  if (yes.act === 'pick' && chain.length === 1) return btn('예', 'ask-step', KEYS.primary, 'tick', { 'data-step': 'both' });
  if (yes.act === 'pick') return pickBtn(yes.label || '예', yes.pick || 'this', null, KEYS.primary);
  return btn(yes.label || '예', 'apply', KEYS.primary, 'tick', { 'data-ds-ask-yes': '1' });
}

/** 첫 단계. */
function startButtons(row: HTMLElement, ask: Ask, recheck: boolean, allowed: Buttons): void {
  const chain = ask.chain || [];
  if (recheck || allowed.apply) row.appendChild(yesButton(ask));
  if (allowed.reject || recheck) {
    row.appendChild(chain.length ? btn('아니요', 'ask-step', KEYS.plain, 'cross', { 'data-step': 'c0' })
      : btn('아니요', 'reject', KEYS.plain, 'cross'));
  }
}

/** 단추 줄 안 — 단계마다 다시 채운다. 마지막 단추만 서버로 보낸다(pick · apply · reject 칸). */
export function fillRow(row: HTMLElement, prop: InboxChange, ask: Ask, step: string): void {
  const chain = ask.chain || [];
  const at = /^c\d+$/.test(step) ? Number(step.slice(1)) : -1;
  clear(row);
  if (step === 'both') {
    row.appendChild(pickBtn('예', 'both', chain[0]!.key, KEYS.primary));
    row.appendChild(pickBtn('아니요', 'this', null, KEYS.plain));
  } else if (at >= 0) {
    chainButtons(row, chain, at);
  } else {
    startButtons(row, ask, prop.action === RECHECK, actionsFor(prop, false));
  }
  const unsure = unsureButton(ask);
  if (unsure) row.appendChild(unsure);
}

/** 이 글 고치기 링크(연결 카드). 우리 화면 주소가 아니면 만들지 않는다. */
function editLink(href: string): HTMLAnchorElement | null {
  return href.charAt(0) === '/' ? el('a', { cls: 'f-btn f-btn-minimal', text: '이 글 고치기', attrs: { href: href, 'data-ds-ask-edit-link': '1' } }) : null;
}

/** 글 고치기 — [고치기] 단추 + 처음엔 숨긴 입력 칸(data-ds-edit — '수정 후 승인' 길이 읽는다). */
export function editPart(prop: InboxChange, ask: Ask): HTMLElement | null {
  const edit = ask.edit || null;
  if (!edit) return null;
  if (edit.where === 'item') return editLink(String(edit.href || ''));
  const row = editRows(prop).filter(function (one) { return one.field === 'text'; })[0];
  if (!row || !actionsFor(prop, false).edit) return null;
  const input = el('textarea', { cls: 'f-input', attrs: { 'data-ds-edit': 'text', rows: 4, 'aria-label': '고친 글' } });
  input.value = row.after === null || row.after === undefined ? '' : String(row.after);
  input.setAttribute('data-ds-orig', input.value);
  input.hidden = true;
  return el('div', { cls: 'f-col f-gap4', children: [btn('고치기', 'ask-edit', 'f-btn-small f-btn-minimal', 'edit', { 'aria-expanded': 'false' }), input] });
}
