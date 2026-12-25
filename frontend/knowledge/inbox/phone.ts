/**
 * 승인 대기의 폰 화면(좁은 화면).
 *
 * - '폰에서 승인 n': 한 칸 고침 카드(지금 규칙 — actionsFor(prop, true).apply)와 질문 카드. 목록 [data-ds-phone-list] 에는 AI
 *   업무 제안도 카드를 넣는다 — 여기서는 제 카드([data-ds-inbox-own])만 지우고 다시 넣는다. 수 · 'n건 더 보기'(처음 세 장)는
 *   목록의 모든 카드로 센다(MutationObserver — 남이 넣어도 맞춘다).
 * - 카드를 누르면 이유 · 근거 · 거절 까닭 칩 · 'PC에서 처리'가 열린다(거절은 PC 와 같은 판정 actionsFor(prop, false)).
 * - 'PC에서 처리할 항목 n': 폰에서 승인할 수 없는 카드(처음부터 접힘)와 'PC에서 처리'로 접은 카드. 누르면 펼친다. AI 업무
 *   제안도 폰에서 승인할 수 없는 것을 이 목록에 넣는다 — 제 카드만 지우고, 수 · 요약 · 보이기는 목록의 모든 카드로 맞춘다.
 * 확인 칸은 폰 카드에도 있다(서버가 다시 본다). 글은 textContent 만 쓴다.
 */

import { el } from '../shell/dom';
import { icon } from '../shell/icon';
import { actionLabel, actionsFor, conflictText, diffRows, summary } from '../shell/review-view';
import * as ask from './ask';
import { rejectBox } from './ask-reject';
import { watch as watchClock } from './clock';
import { stub } from './group';
import { button, confirmBox, detailBits, gates, proofLine, reasonLine, RECHECK, statusLine } from './kit';
import { josa } from './linkpick';
import { build as questionBuild } from './question';
import type { Ask, InboxCard, InboxChange, InboxCtx } from './types';
import { binOf, pcSummary, typeLabel, whenText, type phoneSplit } from './view';

const FIRST = 3;
const PC_HINT = '이 제안은 PC에서 처리해 주세요. 여러 항목이 바뀌는 제안, 새 지식 등록, 사용 중지, 삭제, 연결은 PC에서만 처리할 수 있습니다.';
let expanded = false;
let pcKnow = { n: 0, summary: '' };  // 여기서 넣은 'PC에서 처리할' 지식 카드 수 · 유형 요약

function today(): string {
  const d = new Date();
  const two = function (n: number): string { return (n < 10 ? '0' : '') + n; };
  return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate());
}

function who(prop: InboxChange): HTMLSpanElement {
  if (prop.ai) return el('span', { cls: 'f-ai-mark', text: prop.proposer || 'AI' });
  return el('span', { cls: 'f-row f-gap4 f-small', children: [icon('person', 'f-i-muted'), el('span', { text: prop.proposer || '' })] });
}

function titleText(card: InboxCard, c: InboxCtx): string {
  const prop = card.main;
  if (prop.link && prop.action === RECHECK) {  // 다시 보기 카드 — '연결 뺌' 대신 '다시 보기'
    return '다시 확인 · ' + summary(card, c.display).split(' · ').slice(1).join(' · ');
  }
  if (prop.link) return summary(card, c.display);
  const rows = diffRows(prop.fields, c.display);
  return [typeLabel(c.display, card.type), card.title || card.name, rows.length === 1 ? rows[0]!.label : '']
    .filter(Boolean).join(' · ');
}

function changeRow(prop: InboxChange, c: InboxCtx): HTMLDivElement | null {
  const rows = diffRows(prop.fields, c.display);
  if (rows.length !== 1) return null;
  return el('div', { cls: 'f-row-nw f-small fb-phone-change', children: [el('span', { cls: 'f-muted f-ellipsis', text: rows[0]!.before }),
    icon('arrow-right', 'f-i-muted'), el('span', { cls: 'f-sr', text: '에서' }),
    el('span', { cls: 'f-strong f-ellipsis', text: rows[0]!.after })] });
}

function evidenceChip(card: InboxCard): HTMLSpanElement | null {
  if (card.similar && card.similar.count) {
    return el('span', { cls: 'f-chip f-ellipsis', children: [icon('folder-close'), el('span', { text: '사례 ' + card.similar.count + '건' })] });
  }
  return null;
}

/** 폰에서 정할 수 있는 것 — ⑥ 질문 카드는 [예] 없이 아니요 · 모르겠음 · PC에서 보기, 그 밖은 거절 칸(칩 + 한 줄). */
function answerPart(card: InboxCard, c: InboxCtx, canApply: boolean): HTMLDivElement | null {
  const prop = card.main;
  if (!canApply && prop.link && ask.askOf(prop, card)) return ask.phone(prop, card, c);
  if (actionsFor(prop, false).reject && prop.action !== RECHECK) {  // 다시 보기 카드는 PC 에서만 정한다
    const reject = rejectBox(c, prop);
    reject.hidden = false;
    return reject;
  }
  return null;
}

/** 펼침 칸 — 이유 · 근거 한 줄 · 근거 · (PC 에서 볼 것이면 안내) · 거절 칸 · PC에서 처리. */
function moreBox(card: InboxCard, c: InboxCtx, canApply: boolean): HTMLDivElement {
  const prop = card.main;
  const box = el('div', { cls: 'f-col fb-phone-more', attrs: { 'data-ds-phone-more-box': '1' } });
  box.hidden = true;
  const warn = conflictText(prop);
  if (warn) box.appendChild(el('div', { cls: 'f-callout f-callout-warning', children: [icon('warning-sign'), el('span', { text: warn })] }));
  if (!canApply && !warn) box.appendChild(el('p', { cls: 'f-help', text: PC_HINT }));
  box.appendChild(reasonLine(prop));
  const proof = proofLine(prop);
  if (proof) box.appendChild(proof);
  box.appendChild(detailBits(prop, card, c, true));
  const failed = gates(prop, c);
  if (failed) box.appendChild(failed);
  const answers = answerPart(card, c, canApply);
  if (answers) box.appendChild(answers);
  if (canApply) box.appendChild(el('div', { cls: 'f-actions', children: [button('PC에서 처리', 'later', 'f-btn-minimal', 'time')] }));
  return box;
}

/** 머리 줄(종류 · 올린 이 · 때)과 펼치는 제목. */
function headPart(box: Element, card: InboxCard, c: InboxCtx, canApply: boolean): void {
  const prop = card.main;
  const tag = el('span', { cls: 'f-tag f-tag-minimal', children: [icon(canApply ? 'edit' : 'applications'),
    el('span', { text: canApply ? '한 항목 수정' : typeLabel(c.display, card.type) })] });
  box.appendChild(el('div', { cls: 'f-row f-between', children: [el('div', { cls: 'f-row f-gap4', children: [tag, who(prop)] }),
    el('span', { cls: 'f-small f-muted f-num', text: whenText(prop.created_at, today()) })] }));
  box.appendChild(el('button', { cls: 'fb-phone-card__title f-strong', text: titleText(card, c),
                                 attrs: { type: 'button', 'aria-expanded': 'false', 'data-ds-phone-toggle': '1' } }));
}

/** 질문 카드는 [예] 한 번이 확인이다. 바뀌는 칸이 없으면 확인란 대신 무엇이 바뀌는지만 글로 보인다. */
function confirmPart(box: Element, prop: InboxChange, c: InboxCtx, asked: Ask | null, changed: boolean): void {
  if (!prop.confirm) return;
  if (!asked) {
    box.appendChild(confirmBox(prop, c, josa));
  } else if (!changed) {
    const what = confirmBox(prop, c, josa).textContent!.replace(/\.?\s*확인했습니다$/, '');
    if (/다$/.test(what)) box.appendChild(el('p', { cls: 'f-small fb-ask-change', text: what + '.' }));
  }
}

function footPart(card: InboxCard, c: InboxCtx, canApply: boolean, asked: Ask | null): HTMLDivElement {
  const foot = el('div', { cls: 'f-row-nw' });
  const chip = evidenceChip(card);
  if (chip) foot.appendChild(chip);
  if (canApply) {
    const yes = button(asked ? '예' : actionLabel(c.actions, 'apply'), 'apply', 'f-btn-primary f-push fb-phone-approve', 'tick');
    if (asked) yes.setAttribute('data-ds-ask-yes', '1');  // 확인란 대신 — act 가 확인한 것으로 보낸다
    foot.appendChild(yes);
  }
  if (asked && asked.unsure !== false) foot.appendChild(button('모르겠음', 'ask-unsure', 'f-btn-minimal', 'time'));
  return foot;
}

/** 폰 카드 하나 — canApply 면 [승인](한 칸 고침), 아니면 펼침만. */
function build(card: InboxCard, c: InboxCtx, canApply: boolean): HTMLLIElement {
  const prop = card.main;
  const li = el('li', { cls: 'f-card f-card-e1 f-col fb-phone-card', attrs: { 'data-card-id': card.id, 'data-ds-inbox-own': '1' } });
  const box = el('div', { cls: 'f-col fb-prop', attrs: { 'data-change-id': prop.id } });
  watchClock(box, prop.id);  // 본 시간을 잰다
  headPart(box, card, c, canApply);
  const asked = canApply ? ask.askOf(prop, card) : null;  // 질문 한 줄 · [예] [모르겠음]
  if (asked) box.appendChild(el('p', { cls: 'f-small fb-ask-q', text: asked.question }));
  const change = changeRow(prop, c);
  if (change) box.appendChild(change);
  if (canApply) confirmPart(box, prop, c, asked, !!change);
  const foot = footPart(card, c, canApply, asked);
  if (foot.firstChild) box.appendChild(foot);
  box.appendChild(moreBox(card, c, canApply));
  box.appendChild(statusLine());
  li.appendChild(box);
  return li;
}

/** 카드를 누르면(단추 · 링크 · 입력 칸 말고) 펼침 칸을 열고 닫는다. */
function toggle(target: Element): boolean {
  const card = target.closest('.fb-phone-card');
  if (!card) return false;
  const title = card.querySelector('[data-ds-phone-toggle]');
  if (target.closest('a, input, select, textarea, label') || (target.closest('button') && target.closest('button') !== title)) return false;
  const more = card.querySelector<HTMLElement>('[data-ds-phone-more-box]');
  if (!more) return false;
  more.hidden = !more.hidden;
  if (title) title.setAttribute('aria-expanded', more.hidden ? 'false' : 'true');
  return true;
}

function parts() {
  const section = document.querySelector('[data-ds-inbox-phone]') || document.body;
  const one = function (selector: string): HTMLElement | null { return section.querySelector<HTMLElement>(selector); };
  return { list: one('[data-ds-phone-list]'), count: one('[data-ds-phone-count]'), more: one('[data-ds-phone-more]'),
           pcToggle: one('[data-ds-phone-pc-toggle]'), pcList: one('[data-ds-phone-pc-list]'),
           pcTitle: one('[data-ds-phone-pc-title]'), pcSub: one('[data-ds-phone-pc-sub]') };
}

/** 수 · 접기 — 목록의 모든 카드(AI 업무 제안 포함)로 센다. */
export function fold(): void {
  const p = parts();
  if (!p.list) return;
  const items = Array.from(p.list.children) as HTMLElement[];
  items.forEach(function (item, i) { item.hidden = !expanded && i >= FIRST; });
  if (p.count) p.count.textContent = String(items.length);
  if (p.more) {
    p.more.hidden = expanded || items.length <= FIRST;
    p.more.textContent = '';
    p.more.appendChild(document.createTextNode((items.length - FIRST) + '건 더 보기'));
    p.more.appendChild(icon('chevron-down'));
  }
}

/** 카드 하나 — 정해 주실 것은 질문 카드(폰에서도 답한다), 그 밖은 폰 카드. 여기서 넣은 표시(data-ds-inbox-own)를 붙인다. */
function cardNode(card: InboxCard, c: InboxCtx, canApply: boolean): HTMLLIElement {
  if (card.group) return stub(card);  // 묶음은 PC 에서만
  const out = binOf(card) === 'decide' ? questionBuild(card) : build(card, c, canApply);
  out.setAttribute('data-ds-inbox-own', '1');
  return out;
}

function removeOwn(list: Element): void {
  Array.from(list.querySelectorAll('[data-ds-inbox-own]')).forEach(function (n) { list.removeChild(n); });
}

/** 'PC에서 처리할 항목'에 넣는다 — [보류] 는 감춘다. */
function renderPc(list: Element, cards: InboxCard[], c: InboxCtx): void {
  removeOwn(list);
  cards.forEach(function (card) {
    const folded = cardNode(card, c, false);
    Array.from(folded.querySelectorAll<HTMLElement>('[data-ds-act="later"]')).forEach(function (b) { b.hidden = true; });
    list.appendChild(folded);
  });
}

/** 폰 그리기 — split = view.phoneSplit(…) 결과. */
export function render(split: ReturnType<typeof phoneSplit>, c: InboxCtx): void {
  const p = parts();
  const list = p.list;
  if (!list) return;
  removeOwn(list);
  split.phone.forEach(function (card) { list.appendChild(cardNode(card, c, true)); });
  if (p.pcList) renderPc(p.pcList, split.pc, c);
  pcKnow = { n: split.pc.length, summary: pcSummary(split.pc, c.display) };
  pcRefresh();
  fold();
}

/** 'PC에서 처리할 항목' 묶음 — 수 · 요약 · 보이기를 목록의 모든 카드(AI 업무 제안 포함)로 맞춘다. */
export function pcRefresh(): void {
  const p = parts();
  if (!p.pcList) return;
  const n = p.pcList.children.length;
  const erp = p.pcList.querySelectorAll('[data-ds-inbox-erp-card]').length;
  if (p.pcToggle) p.pcToggle.hidden = !n;
  if (!n) p.pcList.hidden = true;
  if (p.pcTitle) p.pcTitle.textContent = 'PC에서 처리할 항목 ' + n;
  const bits = [pcKnow.n ? pcKnow.summary : '', erp ? 'AI 업무 제안 ' + erp + '건' : ''].filter(Boolean).join(', ');
  if (p.pcSub) p.pcSub.textContent = (pcKnow.n ? '여러 항목이 바뀌거나 새 지식 등록, 사용 중지, 삭제, 연결 제안입니다' : 'PC에서 승인할 수 있는 제안입니다') + '. ' + bits;
}

/** 누름 — 더 보기 · PC 에서 처리할 항목 펼치기 · 카드 펼치기. 받았으면 true. */
export function onClick(target: Element): boolean {
  const p = parts();
  if (p.more && target.closest('[data-ds-phone-more]') === p.more) { expanded = true; fold(); return true; }
  if (p.pcToggle && target.closest('[data-ds-phone-pc-toggle]') === p.pcToggle) {
    p.pcList!.hidden = !p.pcList!.hidden;
    p.pcToggle.setAttribute('aria-expanded', p.pcList!.hidden ? 'false' : 'true');
    return true;
  }
  return toggle(target);
}

/** 남이 목록에 카드를 넣어도 수 · 접기를 맞춘다. */
export function watch(): void {
  const p = parts();
  if (!('MutationObserver' in window)) return;
  if (p.list) new MutationObserver(fold).observe(p.list, { childList: true });
  if (p.pcList) new MutationObserver(pcRefresh).observe(p.pcList, { childList: true });
}
