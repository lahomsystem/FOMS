/** 승인 대기 — 카드 · 표 · 폰이 함께 쓰는 화면 조각. */

import { el, safeJsonParse } from '../shell/dom';
import { backingText, diffRows, evidenceHref, gateRows, similarText, touchText, valueText,
         waitingText } from '../shell/review-view';
import { itemHref } from '../shell/view';
import type { ActionSpec, Display, FieldChange } from '../lib/types';
import { admin, confirmText, gateText, scrub, titleOf, type Josa } from './plain';
import type { InboxCard, InboxChange, InboxCtx, InboxUrls } from './types';
import { typeLabel } from './view';

let memo: InboxCtx | null = null;
/** 연결 다시 보기 카드의 액션 이름(서버 constants.RECHECK_ACTION). */
export const RECHECK = 'link_recheck';

/** 뿌리 data-* 에 실린 주소. */
function urlsOf(attr: (name: string) => string): InboxUrls {
  return { inbox: attr('data-inbox-url'), proposals: attr('data-proposals-url'), bulk: attr('data-bulk-url'),
           recheck: attr('data-recheck-url'), recheckConfirm: attr('data-recheck-confirm-url'),
           releases: attr('data-releases-url'), learned: attr('data-learned-url'),
           page: attr('data-page-url'), itemBase: attr('data-item-base') };
}

/** 화면 값(한 번만 읽는다) — 뿌리 [data-ds-inbox] 의 data-*. */
export function ctx(): InboxCtx | null {
  if (memo) return memo;
  const root = document.querySelector('[data-ds-inbox]');
  if (!root) return null;
  const attr = function (name: string): string { return root.getAttribute(name) || ''; };
  memo = { root, view: attr('data-ds-inbox-view') || 'inbox', isAdmin: attr('data-is-admin') === '1',
           display: safeJsonParse<Display>(attr('data-display'), {}),
           actions: safeJsonParse<ActionSpec[]>(attr('data-actions'), []),
           wideBins: attr('data-wide-bins').split(' ').filter(Boolean),  // ''.split(' ') = [''] 함정
           urls: urlsOf(attr) };
  return memo;
}

export function icon(name: string, extra?: string): HTMLSpanElement {
  return el('span', { cls: 'f-i i-' + name + (extra ? ' ' + extra : ''), attrs: { 'aria-hidden': 'true' } });
}

/** 단추 — cls 는 더할 class, act 는 data-ds-act, iconName 은 앞 아이콘. */
export function button(text: string, act?: string | null, cls?: string,
                       iconName?: string | null): HTMLButtonElement {
  const b = el('button', { cls: 'f-btn' + (cls ? ' ' + cls : ''), attrs: { type: 'button', 'data-ds-act': act || null } });
  if (iconName) b.appendChild(icon(iconName));
  b.appendChild(document.createTextNode(text));
  return b;
}

export function statusLine(attr?: string): HTMLParagraphElement {
  const attrs: Record<string, string> = { role: 'status', 'aria-live': 'polite' };
  attrs[attr || 'data-ds-prop-status'] = '1';
  return el('p', { cls: 'fb-status', attrs: attrs });
}

export function typeTag(ctxv: InboxCtx, card: InboxCard, href?: string | null): HTMLElement {
  const node = el(href ? 'a' : 'span', { cls: 'f-type', attrs: { href } });
  node.appendChild(icon('lightbulb'));
  node.appendChild(document.createTextNode(typeLabel(ctxv.display, card.type)));
  return node;
}

/** 제목 — 종류 이름이 뒤에 또 붙으면 뗀다. */
function headTitle(card: InboxCard, tag: string): string {
  const shown = String(titleOf(card));
  const again = tag && shown.length > tag.length + 1 && shown.slice(-(tag.length + 1)) === ' ' + tag;
  return again ? shown.slice(0, -(tag.length + 1)) : shown;  // 종류 이름이 또 붙으면 한 번만
}

/** 제목 옆 표지 — AI 제안 · 되돌리기. */
function headMarks(head: HTMLElement, main: InboxChange): void {
  const recheck = main.action === RECHECK;  // 다시 보기 카드는 뜻 줄이 누가 승인했는지 말한다
  if (main.ai && !recheck) head.appendChild(el('span', { cls: 'f-ai-mark', text: 'AI 제안' }));
  if (main.rollback_of !== null && main.rollback_of !== undefined) {
    head.appendChild(el('span', { cls: 'f-tag f-tag-minimal', text: '되돌리기' }));
  }
}

export function headOf(card: InboxCard, c: InboxCtx): HTMLDivElement {
  const head = el('div', { cls: 'f-row f-gap4' });
  const href = card.exists ? itemHref(c.urls.itemBase, card.key) : null;
  head.appendChild(typeTag(c, card, href));
  const shown = headTitle(card, typeLabel(c.display, card.type));
  head.appendChild(el(href ? 'a' : 'span', { cls: 'f-strong', text: shown, attrs: { href } }));
  headMarks(head, card.main);
  return head;
}

export function isEmpty(value: unknown): boolean {
  return value === null || value === undefined || value === '' || (Array.isArray(value) && !value.length) ||
    (typeof value === 'object' && !Array.isArray(value) && !Object.keys(value as object).length);
}

/** 사람이 볼 필요 없는 칸 — 근거 종류 · 위치 · 세부 칸, 새로 만들 때의 기본값 칸(옛 카드와 같음). */
const MACHINE_FIELDS = ['evidence_kind', 'evidence_ref', 'payload'];
const CREATE_DEFAULTS = ['status', 'visibility', 'checked_at', 'confidence'];

export function shownFields(prop: InboxChange): FieldChange[] {
  return (prop.fields || []).filter(function (row) {
    return MACHINE_FIELDS.indexOf(row.field) < 0 && !(prop.op === 'create' && CREATE_DEFAULTS.indexOf(row.field) >= 0);
  });
}

/** 바뀌는 칸 표 — 지금 값이 모두 비었으면 '지금' 칸을 뺀다. */
export function diffTable(prop: InboxChange, c: InboxCtx): HTMLDivElement {
  const fields = shownFields(prop);
  const rows = diffRows(fields, c.display);
  const withBefore = fields.some(function (row) { return !isEmpty(row.before); });
  const table = el('table', { cls: 'f-table f-table-compact fb-diff' });
  table.appendChild(el('caption', { cls: 'f-sr', text: '바뀌는 항목' }));
  const titles = withBefore ? ['항목', '현재', '승인 후'] : ['항목', '내용'];
  table.appendChild(el('thead', { children: [el('tr', { children: titles.map(function (t) {
    return el('th', { text: t, attrs: { scope: 'col' } });
  }) })] }));
  const body = el('tbody');
  rows.forEach(function (row) {
    const after = el('td', { cls: 'f-strong fb-diff__after', text: row.after });
    if (row.proposed !== null) after.appendChild(el('span', { cls: 'f-small f-muted fb-diff__was', text: '처음 제안: ' + row.proposed }));
    const cells = [el('th', { cls: 'f-muted', text: row.label, attrs: { scope: 'row' } })];
    if (withBefore) cells.push(el('td', { cls: 'f-muted', text: row.before }));
    cells.push(after);
    body.appendChild(el('tr', { children: cells }));
  });
  table.appendChild(body);
  return el('div', { cls: 'f-section fb-diff-wrap', children: [table] });
}

/** 이유 글 — 앞의 기계 머리('자료 계획 —' · '밤 배우기 이어 붙이기 —' · '쌓인 지식 잇기(되채우기) —')와 끝의 기록용 꼬리
 *  ('(… 결정 D…)')는 화면에서 뺀다(데이터에는 남음). */
function rawReason(prop: InboxChange): string {
  return String(prop.reason || '').replace(/^(?:자료 계획|밤 배우기 이어 붙이기|쌓인 지식 잇기\(되채우기\)) — /, '')
    .replace(/\s*\((?:[^()]*결정[^()]*|D\d+(?:\s*·\s*D\d+)*)\)\s*$/, '');
}

export function reasonText(prop: InboxChange): string {
  return scrub(rawReason(prop));
}

export function reasonLine(prop: InboxChange): HTMLParagraphElement {
  return el('p', { children: [el('span', { cls: 'f-strong', text: prop.ai ? 'AI가 제안한 이유: ' : '이유: ' }),
                               el('span', { text: reasonText(prop) })] });
}

/** 연결 카드 맨 위 — 무엇을 어디에 잇는지 한 문장(서버 link.sentence) + 두 지식 글 앞부분 나란히(prop.glance).
 *  asked 면 물음 줄(link.question)이 문장을 대신하니 문장은 뺀다. 연결이 아니면 빈 목록. */
function glanceRow(label: string | undefined, text: string): HTMLParagraphElement {
  return el('p', { cls: 'f-small', children: [el('span', { cls: 'f-strong', text: '「' + label + '」 글: ' }),
                                               el('span', { cls: 'f-muted', text: text || '(보일 글이 없습니다)' })] });
}

export function linkLines(prop: InboxChange, asked?: boolean): HTMLElement[] {
  const link = prop.link, out: HTMLElement[] = [], g = prop.glance;
  if (!link || !link.sentence) return out;
  if (!asked) out.push(el('p', { cls: 'f-strong', text: link.sentence }));
  if (g && (g.from || g.to)) out.push(el('div', { cls: 'f-col f-gap4 fb-glance', children: [glanceRow(link.from_label, g.from), glanceRow(link.to_label, g.to)] }));
  return out;
}

/** 연결 카드의 이유 줄을 보일까 — 문장이 있는 카드에서 토막 말('…이어요' · '…자세히 풂')은 문장이 대신한다. */
export function reasonShown(prop: InboxChange): boolean {
  if (!prop.link || !prop.link.sentence) return true;
  const text = reasonText(prop).trim();
  return /(?:[다요까]|[.!?])$/.test(text) && !/이어요$/.test(text);
}

/** 근거 한 줄 — 상담 글 · 지식 글은 굵은 머리 + 「글」, 이름 없음은 서버 글 그대로. 없으면 null. */
const PROOF_HEADS: Record<string, string> = { 'case': '상담 내용: ', item: '지식 내용: ' };

export function proofLine(prop: InboxChange): HTMLParagraphElement | null {
  const proof = prop.proof;
  if (!proof || !proof.text) return null;
  if (!PROOF_HEADS[proof.from]) return el('p', { text: proof.text });
  return el('p', { children: [el('span', { cls: 'f-strong', text: PROOF_HEADS[proof.from] }),
                               el('span', { text: "'" + proof.text + "'" })] });
}

/** 사람이 읽을 근거만 — 'xxx:' 머리 근거 자리와 '…@v3' 판은 기계 근거라 안 보인다(바깥 https:// 는 보인다). */
export const MACHINE_REF = /^[a-z][a-z0-9_]*:(?!\/\/)|@v\d+$/;

function photoChips(prop: InboxChange): HTMLDivElement {
  const row = el('div', { cls: 'f-row f-gap4' });
  prop.photos!.forEach(function (ref, i) {
    const href = evidenceHref(ref);
    const chip = el(href ? 'a' : 'span', { cls: 'f-chip', attrs: { href, target: href ? '_blank' : null,
                                                                  rel: href ? 'noopener' : null } });
    chip.appendChild(icon('camera'));
    chip.appendChild(document.createTextNode('사진 ' + (i + 1)));
    row.appendChild(chip);
  });
  return row;
}

/** 카드의 첫 제안에만 붙는 줄 — 비슷한 사례 · 뒷받침 · 기다림 · 함께 닿는 지식. */
function primaryLines(box: HTMLElement, card: InboxCard): void {
  const small = function (text: string): void { box.appendChild(el('p', { cls: 'f-small', text })); };
  if (card.similar && card.similar.count) small(similarText(card.similar));
  [backingText(card.backing), waitingText(card.waiting)].forEach(function (text) {
    if (text) small(text);
  });
  if (card.touches && card.touches.total) small(touchText(card.touches, card.copies));
}

/** '자세히 보기' 안 — 사진 · 사람 근거 · 비슷한 사례 · 함께 닿는 지식(있을 때만) · 누가 언제. */
export function detailBits(prop: InboxChange, card: InboxCard, _c: InboxCtx, primary?: boolean): HTMLDivElement {
  const box = el('div', { cls: 'f-col f-gap4' });
  if (prop.photos!.length) box.appendChild(photoChips(prop));
  const refs = prop.evidence!.filter(function (ref) { return !MACHINE_REF.test(ref); });
  if (refs.length) {
    const list = el('ul', { cls: 'f-col f-gap4 f-small' });
    refs.forEach(function (ref) { list.appendChild(el('li', { text: ref })); });
    box.appendChild(list);
  }
  if (primary) primaryLines(box, card);
  box.appendChild(el('p', { cls: 'f-small f-muted', text: [prop.proposer, prop.created_at,
    prop.visible_to ? '볼 수 있는 사람 ' + prop.visible_to : ''].filter(Boolean).join(' · ') }));
  return box;
}

/** 걸린 자동 검사만(통과 · 아직은 안 보인다). 없으면 null. */
export function gates(prop: InboxChange, c: InboxCtx): HTMLDivElement | null {
  const failed = gateRows(prop.gates, c.display).filter(function (gate) { return gate.cls === 'is-fail'; });
  if (!failed.length) return null;
  const row = el('div', { cls: 'f-row f-gap4', attrs: { role: 'list', 'aria-label': '자동 검사에서 문제가 나온 항목' } });
  failed.forEach(function (gate) {
    row.appendChild(el('span', { cls: 'f-tag f-tag-minimal f-tag-danger', text: gateText(gate),
                                 attrs: { role: 'listitem' } }));
  });
  return row;
}

/** 확인 칸에 쓸 글. josa(조사 고르기)가 없으면 조사를 나란히 적는다. */
function confirmSaid(prop: InboxChange, c: InboxCtx, josa: Josa | undefined): string {
  const confirm = prop.confirm!;
  if (MACHINE_FIELDS.indexOf(confirm.field) >= 0) {  // 근거 칸은 화면에 안 보이니 그 카드에서 실제로 확인할 일을 말한다
    return prop.link ? '두 지식이 이어지는 게 맞는지 확인했습니다' : '근거 내용이 맞는지 확인했습니다';
  }
  const row = (prop.fields || []).filter(function (r) { return r.field === confirm.field; })[0];
  const label = (row && row.label) || (c.display.fields || {})[confirm.field] || '바뀌는 값';
  const shown = valueText(confirm.field, confirm.value, c.display);
  const isLong = confirm.field === 'text' || String(shown).length > 40;
  if (josa) return confirmText(label, shown, isLong, josa);
  return label + '을(를) 확인했습니다' + (isLong ? '' : ': ' + shown);
}

/** 등급 B 확인 칸 — 글 칸 · 40자 넘는 값은 값을 다시 붙이지 않는다(바로 위 표에 있다). */
export function confirmBox(prop: InboxChange, c: InboxCtx, josa?: Josa): HTMLLabelElement {
  return el('label', { cls: 'f-check fb-confirm', children: [el('input', { attrs: { type: 'checkbox', 'data-ds-confirm': '1' } }),
    el('span', { text: confirmSaid(prop, c, josa) })] });
}

/** 카드 맨 아래 접힌 '자세히(관리용)' — 걷어 낸 결정 번호 · 영어 키 · 원래 이유 글. 바뀐 게 없으면 null. */
export function adminDrawer(prop: InboxChange, card: InboxCard): HTMLElement | null {
  const raw = rawReason(prop), rows: string[] = [];
  if (raw && scrub(raw) !== raw) rows.push('원래 이유 글: ' + String(prop.reason || ''));
  if (card.key) rows.push('지식 키: ' + card.key);
  return admin(rows);
}
