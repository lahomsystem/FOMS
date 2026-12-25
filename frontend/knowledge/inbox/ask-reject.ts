/** 거절 칸 — 까닭 칩 · 까닭 문장 단추 · 직접 쓰는 한 줄. 열고 닫기와 보내기는 모두 data-ds-reject-box 로 찾는다. */

import { el } from '../shell/dom';
import { actionChoices } from '../shell/review-view';
import { btn } from './ask-row';
import { button, RECHECK } from './kit';
import type { Ask, InboxChange, InboxCtx } from './types';

const MIN_NOTE = 2;
const LINK_HEAD = '연결하지 않는 이유를 한 줄로 적어 주세요. AI가 다음 학습 때 참고합니다.';
const DROP_HEAD = '연결을 해제하는 이유를 한 줄로 적어 주세요. AI가 다음 학습 때 참고합니다.';
const ANSWER_CODES = ['knowledge_right', 'outside_right', 'both_right'];  // 질문 카드의 답 까닭 — 거절 칩에는 안 보인다

/** 거절 보내기가 켜지는가 — 칩이 있으면 하나 골랐고, 한 줄을 MIN_NOTE 자 넘게(서버와 같은 2자) 적었을 때. */
export function rejectReady(box: Element | null | undefined): boolean {
  const input = box && box.querySelector<HTMLInputElement>('[data-ds-reject-note]');
  const chips = box ? Array.from(box.querySelectorAll('[data-reject-code]')) : [];
  const picked = !chips.length || chips.some(function (chip) { return chip.getAttribute('aria-pressed') === 'true'; });
  return !!input && picked && input.value.trim().length >= MIN_NOTE;
}

function syncReject(box: Element | null): void {
  const send = box && box.querySelector<HTMLButtonElement>('[data-ds-act="reject-send"]');
  if (send) send.disabled = !rejectReady(box);
}

/** 까닭 칩 하나 고르기 — 누르면 눌림 표시만(바로 보내지 않는다). */
export function pickChip(chip: Element): void {
  const box = chip.closest('[data-ds-reject-box]')!;
  Array.from(box.querySelectorAll('[data-reject-code]')).forEach(function (one) {
    one.setAttribute('aria-pressed', one === chip ? 'true' : 'false');
  });
  syncReject(box);
}

/** 같은 내용 카드의 까닭 칩 줄. */
function reasonChips(c: InboxCtx): HTMLDivElement {
  const row = el('div', { cls: 'f-row f-gap4 fb-reject-chips', attrs: { role: 'group', 'aria-label': '거절 사유' } });
  actionChoices(c.actions, 'reject', 'code').filter(function (choice) {
    return ANSWER_CODES.indexOf(choice.value) < 0;
  }).forEach(function (choice) {
    const chip = button(choice.label, 'reject-code', 'f-btn-small f-btn-outlined');
    chip.setAttribute('data-reject-code', choice.value);
    chip.setAttribute('aria-pressed', 'false');
    row.appendChild(chip);
  });
  return row;
}

/** 한 줄 칸 위의 안내 — 연결 · 다시 보기 카드는 머리글만, 같은 내용 카드는 까닭 칩까지. */
function rejectHead(box: HTMLElement, c: InboxCtx, link: boolean, recheck: boolean, id: string): void {
  if (link) {
    box.appendChild(el('label', { cls: 'f-h6', text: recheck ? DROP_HEAD : LINK_HEAD, attrs: { 'for': id } }));
    return;
  }
  box.appendChild(el('span', { cls: 'f-h6', text: '거절 사유를 고르고 한 줄로 적어 주세요.' }));
  box.appendChild(reasonChips(c));
}

/** 거절 칸 — 같은 내용 카드는 칩 하나 고르기 + 한 줄, 연결 · 다시 보기 카드는 한 줄만(코드 other · 빼기). */
export function rejectBox(c: InboxCtx, prop?: InboxChange | null): HTMLDivElement {
  const link = !!(prop && prop.link);
  const recheck = !!(prop && prop.action === RECHECK);
  const box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-reject-box': '1' } });
  box.hidden = true;
  const id = 'fb-reject-' + (prop ? prop.id : 'x');
  rejectHead(box, c, link, recheck, id);
  const input = el('input', { cls: 'f-input', attrs: { id: id, type: 'text', maxlength: 80, 'data-ds-reject-note': '1',
                                                       'aria-label': link ? null : '거절 사유 한 줄' } });
  input.addEventListener('input', function () { syncReject(box); });
  const send = button(recheck ? '연결 해제 확정' : '거절 확정', 'reject-send', '');
  send.disabled = true;
  box.appendChild(el('div', { cls: 'fb-reject-line', children: [input, send] }));
  return box;
}

/** 질문 카드의 거절 칸 — 까닭 문장 단추 + 직접 쓰는 한 줄(선택). */
export function noBox(prop: InboxChange, ask: Ask): HTMLDivElement {
  const box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-reject-box': '1' } });  // 열고 닫기 · 보내기는 거절 칸 길
  box.hidden = true;
  const reasons = ((ask.no && ask.no.reasons) || []).slice(0, 3);
  box.appendChild(el('span', { cls: 'f-h6', text: reasons.length ? '아니라면 이유를 하나 눌러 주세요.' : '아니라면 이유를 한 줄로 적어 주세요.' }));
  if (reasons.length) {
    box.appendChild(el('div', { cls: 'f-col f-gap4 fb-ask-reasons', children: reasons.map(function (text) {
      return btn(text, 'ask-reason', 'f-btn-outlined', null, { 'data-reason': text });
    }) }));
  }
  const id = 'fb-reject-' + prop.id;
  const input = el('input', { cls: 'f-input', attrs: { id: id, type: 'text', maxlength: 80, 'data-ds-reject-note': '1',
                                                       'aria-label': '직접 쓰기(선택)', placeholder: '직접 쓰려면 한 줄로 적어 주세요(선택)' } });
  const send = button('이 글로 거절', 'reject-send', '');
  send.disabled = true;
  input.addEventListener('input', function () { send.disabled = !rejectReady(box); });
  box.appendChild(el('div', { cls: 'fb-reject-line', children: [input, send] }));
  return box;
}
