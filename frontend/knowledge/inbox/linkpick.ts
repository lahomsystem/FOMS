/**
 * 규칙 잇기 · 다시 보기 카드의 물음과 고르기 단추. 있는 카드 상자 안의 줄만 만든다.
 *
 * - 연결 카드: 물음 · [「끝」 연결](승인) · [「고를 곳」 연결](서버가 준 choices — 둘까지) · [둘 다 연결](고를 곳이 하나일 때만 —
 *   누르면 '언제 어느 쪽인지' 한 줄 칸, 비워도 된다) · [거절](한 줄 칸) · [보류].
 * - 다시 보기 카드: 물음 · [연결 유지] · [연결 대상 변경] · [연결 해제](까닭 한 줄을 꼭) · [보류].
 * - 끝 이름이 적힌 단추를 누르는 것이 확인이다(확인 칸 없음). 보낼 본문은 bodyOf 가 만든다.
 */

import { el } from '../shell/dom';
import { actionLabel, actionsFor } from '../shell/review-view';
import { rejectBox } from './ask-reject';
import { button, RECHECK } from './kit';
import type { InboxChange, InboxCtx, PickChoice } from './types';

const WHEN_HEAD = '어떤 경우에 어느 쪽이 해당하는지 한 줄로 적어 주세요. 비워 두어도 됩니다.';

const DIGIT_FINAL = [21, 8, 0, 16, 0, 0, 1, 8, 8, 0];   // 영 일 이 삼 사 오 육 칠 팔 구 의 받침(영=ㅇ 21 · 일 · 칠 · 팔=ㄹ 8)

export interface PickOptions {
  to?: string | null;
  when?: string;
  note?: string;
  viewMs?: number;
}

export interface PickBody {
  pick: string;
  base_version: number | null;
  to?: string;
  when?: string;
  note?: string;
  view_ms?: number;
}

/** 끝 글자 받침 — 없으면 0, ㄹ 은 8, 한글 · 숫자가 아니면 -1. 따옴표 · 물결 같은 글자가 아닌 끝은 건너뛴다. */
function final(word: string): number {
  const text = String(word || '').replace(/[^0-9A-Za-z가-힣]+$/, '');
  const code = text.charCodeAt(text.length - 1);
  if (code >= 0x30 && code <= 0x39) return DIGIT_FINAL[code - 0x30]!;
  return code >= 0xAC00 && code <= 0xD7A3 ? (code - 0xAC00) % 28 : -1;
}

/** 조사 — kind 'eul'(을/를) · 'i'(이/가) · 'wa'(과/와) · 'ro'(으로/로). */
export function josa(word: string, kind: string): string {
  const f = final(word);
  if (kind === 'ro') return f > 0 && f !== 8 ? '으로' : '로';
  const pair = kind === 'i' ? ['이', '가'] : kind === 'wa' ? ['과', '와'] : ['을', '를'];
  return f > 0 ? pair[0]! : pair[1]!;
}

function ends(prop: InboxChange): { from: string; to: string } {
  const link: Partial<NonNullable<InboxChange['link']>> = prop.link || {};
  return { from: String(link.from_label || link.from || ''), to: String(link.to_label || link.to || '') };
}

/** 물음 한 줄. */
export function question(prop: InboxChange): HTMLParagraphElement {
  const e = ends(prop);
  const ask = "'" + e.from + "'" + josa(e.from, 'eul') + " '" + e.to + "'" + josa(e.to, 'wa');
  if (prop.action !== RECHECK && prop.link && prop.link.question) return el('p', { cls: 'f-h6', text: prop.link.question });  // 종류 뜻이 드러나는 물음
  const text = ask + (prop.action === RECHECK ? ' 연결한 것이 맞습니까?' : ' 연결할까요?');
  return el('p', { cls: 'f-h6', text: text });
}

function pickButton(text: string, pick: string, to: string | null, cls: string, icon?: string): HTMLButtonElement {
  const b = button(text, 'pick', cls, icon);
  b.setAttribute('data-pick', pick);
  if (to) b.setAttribute('data-pick-to', to);
  return b;
}

/** '둘 다 잇기' 한 줄 칸(처음엔 숨김). */
function bothBox(prop: InboxChange, choice: PickChoice): HTMLDivElement {
  const id = 'fb-when-' + prop.id;
  const box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-pick-both-box': '1' } });
  box.hidden = true;
  box.appendChild(el('label', { cls: 'f-h6', text: WHEN_HEAD, attrs: { 'for': id } }));
  const input = el('input', { cls: 'f-input', attrs: { id: id, type: 'text', maxlength: 80, 'data-ds-pick-when': '1' } });
  box.appendChild(el('div', { cls: 'fb-reject-line', children: [input, pickButton('둘 다 연결', 'both', choice.key, 'f-btn-primary')] }));
  return box;
}

/** 다시 보기 카드의 단추들. */
function recheckButtons(bar: HTMLElement, choices: PickChoice[]): void {
  bar.appendChild(pickButton('연결 유지', 'keep', null, 'f-btn-primary', 'tick'));
  choices.forEach(function (ch) {
    bar.appendChild(pickButton("'" + ch.label + "'" + josa(ch.label, 'ro') + ' 연결 대상 변경', 'other', ch.key, ''));
  });
  bar.appendChild(button('연결 해제', 'reject', 'f-btn-minimal', 'cross'));
}

/** 연결 카드의 단추들. */
function linkButtons(bar: HTMLElement, prop: InboxChange, c: InboxCtx, choices: PickChoice[], ok: boolean): void {
  const e = ends(prop);
  if (ok) bar.appendChild(pickButton("'" + e.to + "'" + josa(e.to, 'wa') + ' 연결', 'this', null, 'f-btn-primary', 'tick'));
  choices.forEach(function (ch) { bar.appendChild(pickButton("'" + ch.label + "'" + josa(ch.label, 'wa') + ' 연결', 'other', ch.key, '')); });
  if (ok && choices.length === 1) bar.appendChild(button('둘 다 연결', 'pick-both', ''));
  bar.appendChild(button(actionLabel(c.actions, 'reject'), 'reject', 'f-btn-minimal', 'cross'));
}

/** 단추 줄 + (둘 다 한 줄 칸) + 거절 · 빼기 한 줄 칸. */
export function actions(prop: InboxChange, c: InboxCtx): HTMLDivElement {
  const choices = (prop.choices || []).slice(0, 2);
  const recheck = prop.action === RECHECK;
  const ok = actionsFor(prop, false).apply;
  const bar = el('div', { cls: 'f-actions fb-pick' });
  if (recheck) recheckButtons(bar, choices);
  else linkButtons(bar, prop, c, choices, ok);
  bar.appendChild(button('보류', 'later', 'f-btn-minimal', 'time'));
  const hint = !recheck && choices.length ? [el('p', { cls: 'f-small f-muted', text: '어느 것과 이을까요? 맞는 것을 하나 누르세요. 다 아니면 [' +
    actionLabel(c.actions, 'reject') + ']를 누르세요.' })] : [];
  const wrap = el('div', { cls: 'f-col', children: [...hint, bar] });
  if (!recheck && ok && choices.length === 1) wrap.appendChild(bothBox(prop, choices[0]!));
  wrap.appendChild(rejectBox(c, prop));
  return wrap;
}

/** 보낼 본문 — pick · 고른 끝 · (둘 다 한 줄) · (까닭 한 줄) · 기준 판 · (잰 시간 — 1ms 이상일 때만). */
export function bodyOf(prop: InboxChange, pick: string, opts?: PickOptions): PickBody {
  const o = opts || {};
  const body: PickBody = { pick: pick, base_version: prop.base_version === undefined ? null : prop.base_version };
  if (o.to) body.to = o.to;
  if (o.when) body.when = o.when;
  if (o.note) body.note = o.note;
  const ms = Math.round(Number(o.viewMs) || 0);
  if (ms >= 1) body.view_ms = ms;
  return body;
}
