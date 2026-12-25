/**
 * 승인 대기의 PC 지식 고침 카드 하나.
 *
 * 머리 → 승인의 뜻 → (연결 카드: 물음) → 기준 판 바뀜 경고 → (문장 · 금액) 바뀌는 칸 → 이유 → 근거 한 줄 → 자세히 보기 →
 * 걸린 자동 검사 → 확인 칸 → 고칠 칸(처음엔 숨김) → 결정 단추(승인 · 고쳐서 승인 · 거절 · 나중에, 연결 · 다시 보기 카드는
 * 끝 이름이 적힌 고르기 단추) → 거절 칸(처음엔 숨김) → 알림 줄 → 같은 지식에 붙은 제안.
 * 카드를 본 시간은 clock 이 제안 번호로 잰다. 단추 이름은 이름 있는 동작 목록에서 온다. 누름은 act 가 받는다.
 */

import { el } from '../shell/dom';
import { icon } from '../shell/icon';
import { actionsFor, conflictText, editsFrom, summary, type Edits } from '../shell/review-view';
import type { Card } from '../lib/types';
import * as ask from './ask';
import { block as bundleBlock } from './bundle';
import { watch } from './clock';
import { build as groupBuild } from './group';
import { adminDrawer, confirmBox, detailBits, diffTable, gates, headOf,
         linkLines, proofLine, reasonLine, reasonShown, RECHECK, statusLine } from './kit';
import * as linkpick from './linkpick';
import { block as mergeBlock } from './merge';
import type { InboxCard, InboxChange, InboxCtx, Price } from './types';
import { sideTable } from './side';

const EDIT_LABEL = '고친 값으로 승인';

/** 고친 값 — 입력 칸이 처음 제안과 다르면 그 값들, 아니면 null. */
export function editsOf(box: Element, prop: InboxChange): Edits | null {
  const values: Record<string, string> = {};
  Array.from(box.querySelectorAll<HTMLInputElement>('[data-ds-edit]')).forEach(function (input) {
    values[input.getAttribute('data-ds-edit')!] = input.value;
  });
  return editsFrom(prop, values);
}

/** [승인] 한 단추 — 고친 값이 있으면 이름이 '고친 값으로 승인'. */
export function syncApply(box: Element, prop: InboxChange): void {
  const button = box.querySelector('[data-ds-act="apply"]');
  if (!button || button.hasAttribute('data-ds-ask-yes')) return;  // 질문 카드의 [예] 는 ask 가 이름을 정한다
  if (!button.hasAttribute('data-ds-label')) button.setAttribute('data-ds-label', button.textContent || '');
  const text = editsOf(box, prop) ? EDIT_LABEL : button.getAttribute('data-ds-label')!;
  const tail = button.childNodes[button.childNodes.length - 1];
  if (tail && tail.nodeType === 3) (tail as Text).data = text;
}

/** 확인이 필요한 제안은 확인란에 체크해야 [승인]이 눌린다. */
export function syncGate(box: Element): void {
  const need = box.querySelector<HTMLInputElement>('[data-ds-confirm]');
  const button = box.querySelector<HTMLButtonElement>('[data-ds-act="apply"]');
  if (!need || !button) return;
  button.disabled = !need.checked;
  if (need.checked) button.removeAttribute('title');
  else button.setAttribute('title', '바뀌는 값을 확인하고 확인란에 체크하면 눌러집니다.');
}

/** 계산기 금액 한 줄(값을 볼 수 없는 사람에게는 이름만). */
function priceLine(price: Price): string {
  if (price.exists === false) return '금액: 견적 계산기에서 이 옵션을 찾지 못했습니다. 견적 계산기의 옵션 이름을 확인해 주세요.';
  const value = price.hidden ? '(금액은 가격 재량 권한이 있는 사람에게만 보입니다)' : '현재 ' + (price.value || '금액 없음');
  return "금액: 견적 계산기 '" + (price.label || '') + "', " + value;
}

/** 문장 카드 — AI · 직원이 알게 될 글 · 금액 줄. 합치기 · 묶음 · 결정 기록 카드는 제 줄을 그린다. */
function sentenceBlock(prop: InboxChange): HTMLElement {
  if (prop.merge) return mergeBlock(prop)!;
  if (prop.bundle) return bundleBlock(prop)!;
  const box = el('div', { cls: 'f-col f-gap4' });
  if (prop.sentence) {
    box.appendChild(el('span', { cls: 'f-h6', text: 'AI와 직원이 참고할 내용' }));
    box.appendChild(el('p', { cls: 'f-quote', text: prop.sentence }));
  }
  const prices = prop.prices || [];
  prices.forEach(function (price) { box.appendChild(el('p', { cls: 'f-small', text: priceLine(price) })); });
  if (prices.length) box.appendChild(el('p', { cls: 'f-help', text: '견적 계산기의 금액을 바꾸면 이 금액도 함께 바뀝니다.' }));
  return box;
}

/** 카드 상자 하나를 채우는 동안 함께 보는 것. */
interface Draw {
  box: HTMLDivElement;
  prop: InboxChange;
  card: InboxCard;
  c: InboxCtx;
  primary: boolean;
  /** 연결 고르기 단추를 쓰는 카드. */
  pick: boolean;
  /** 서버가 질문을 내린 카드 — 질문 한 줄 + 예 · 아니요 · 모르겠음. */
  asked: ReturnType<typeof ask.askOf>;
}

function warning(text: string): HTMLDivElement {
  return el('div', { cls: 'f-callout f-callout-warning', attrs: { role: 'note' },
                     children: [icon('warning-sign'), el('span', { text: text })] });
}

/** 물음 위쪽 — 붙은 제안의 요약 · 연결 줄 · 승인의 뜻 · 물음 · 기준 판 바뀜 경고. */
function lead(d: Draw): void {
  const { box, prop, card, c, primary, pick, asked } = d;
  if (!primary) {
    const view = { main: prop, type: card.type, name: card.name } as unknown as Card;
    box.appendChild(el('p', { cls: 'f-strong', text: summary(view, c.display) }));
  }
  linkLines(prop, pick && prop.action !== RECHECK).forEach(function (n) { box.appendChild(n); });  // 무엇을 어디에 잇는지
  if (primary && prop.meaning) box.appendChild(el('p', { cls: 'f-small f-muted', text: prop.meaning }));
  if (asked) box.appendChild(ask.question(prop, asked)); else if (pick) box.appendChild(linkpick.question(prop));
  const warn = conflictText(prop);
  if (warn) box.appendChild(warning(warn));
}

/** 바뀌는 칸 · 이유 · 근거 한 줄. */
function content(d: Draw): void {
  const { box, prop, card, c, primary, pick } = d;
  const sentence = primary && card.bin === 'content';  // 문장 카드
  const names = primary && (card.bin === 'names' || card.bin === 'mark');  // 묶음 줄이 이유를 대신한다
  if (!pick) box.appendChild(sentence ? sentenceBlock(prop) : diffTable(prop, c));
  if (!names && prop.action !== RECHECK && reasonShown(prop)) box.appendChild(reasonLine(prop));  // 다시 보기는 뜻 줄과 같은 말
  const proof = proofLine(prop);
  if (proof) box.appendChild(proof);
}

function sideFor(d: Draw): HTMLDivElement | null {
  const { prop, c, pick, asked } = d;
  if (pick) return (prop.fields || []).length ? diffTable(prop, c) : null;
  return sideTable(prop, c, actionsFor(prop, false).edit && !asked);
}

function drawer(d: Draw): HTMLDetailsElement {
  const detail = el('details', { cls: 'fb-drawer' });
  detail.appendChild(el('summary', { cls: 'f-small', text: '자세히 보기' }));
  const side = sideFor(d);
  if (side) detail.appendChild(side);
  detail.appendChild(detailBits(d.prop, d.card, d.c, d.primary));
  return detail;
}

/** 결정 단추 줄 — 질문 · 고르기 · 보통 단추 가운데 하나. */
function decide(d: Draw): HTMLElement {
  const { prop, card, c, pick, asked } = d;
  if (asked) return ask.block(prop, card, c);
  return pick ? linkpick.actions(prop, c) : ask.actions(prop, c);
}

/** 확인 칸에 체크하고 값을 고치는 데 따라 [승인] 단추를 맞춘다. */
function follow(box: Element, prop: InboxChange): void {
  box.addEventListener('change', function (e) {
    const target = e.target as Element | null;
    if (target && target.hasAttribute && target.hasAttribute('data-ds-confirm')) syncGate(box);
  });
  box.addEventListener('input', function (e) {
    const target = e.target as Element | null;
    if (target && target.hasAttribute && target.hasAttribute('data-ds-edit')) syncApply(box, prop);
  });
  syncGate(box);
}

/** 제안 하나(카드의 첫 제안 또는 붙은 제안). */
function proposal(prop: InboxChange, card: InboxCard, c: InboxCtx, primary: boolean): HTMLDivElement {
  const box = el('div', { cls: 'f-col fb-prop' + (primary ? '' : ' fb-prop--attached'), attrs: { 'data-change-id': prop.id } });
  watch(box, prop.id);  // 본 시간 — 제안 번호로(다시 그려도 이어 간다)
  const pick = !!(primary && (card.bin === 'rules' || (prop.choices || []).length) && prop.link);  // 규칙 잇기 · 고를 곳이 있는 연결
  const asked = primary ? ask.askOf(prop, card) : null;
  const d: Draw = { box, prop, card, c, primary, pick, asked };
  lead(d);
  content(d);
  box.appendChild(drawer(d));
  const failed = gates(prop, c);
  if (failed) box.appendChild(failed);
  if (prop.confirm && !asked && !(prop.base && prop.base.changed)) box.appendChild(confirmBox(prop, c, linkpick.josa));
  box.appendChild(decide(d));
  box.appendChild(statusLine());
  follow(box, prop);
  const admin = adminDrawer(prop, card);
  if (admin) box.appendChild(admin);
  return box;
}

/** 카드 하나 — li(data-card-id). */
export function build(card: InboxCard, c: InboxCtx): HTMLLIElement {
  if (card.group) return groupBuild(card);  // 묶음 카드
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-icard', attrs: { 'data-card-id': card.id } });
  li.appendChild(headOf(card, c));
  li.appendChild(proposal(card.main, card, c, true));
  const attached = card.attached!;
  if (attached.length) {
    const more = el('details', { cls: 'fb-drawer' });
    more.appendChild(el('summary', { cls: 'f-small', text: '같은 지식에 대한 다른 제안 ' + attached.length + '건' }));
    attached.forEach(function (prop) { more.appendChild(proposal(prop, card, c, false)); });
    li.appendChild(more);
  }
  return li;
}
