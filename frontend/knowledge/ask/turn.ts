/**
 * 물어보기 화면 그리기 — 물음 한 칸 · 답 카드 · '이 답이 읽은 것' 옆 창. 받은 값을 DOM 으로만 바꾼다(요청과 상태는 main.ts).
 *
 * - 물음 한 칸: 서버가 준 **가린 글** + 가린 갈래 꼬리표('손님 이름' · '전화' …) + 'N곳을 가려서 보냄'.
 * - 답 카드: 근거 칩의 회사 지식은 카드를 열 수 있는 사람만 링크이고, 연결을 따라가 찾은 지식은 이름 끝에 '(연결로 찾음)'이 붙는다.
 *   팀에 묻기 단추와 피드백 단추는 내 질문에만 있다.
 * - 답 판정은 answer-view.ts, 화면 값은 view.ts. 글은 textContent 만.
 */

import type { Display, Names } from '../lib/types';
import { clear, el } from '../shell/dom';
import { answerView, type AnswerView, type Chip } from './answer-view';
import type { Answer, CardOptions, MaskedKind } from './types';
import { certaintyTag, clockOf, erpChips, kindTag, secsLabel, type ReadTool, type ReadView, type ReadVisit } from './view';

interface Tag {
  text: string;
  tone?: string;
  minimal?: boolean;
  icon?: string;
}

/** 디자인 시스템 아이콘(장식). */
export function icon(name: string, extra?: string): HTMLSpanElement {
  return el('span', { cls: 'f-i i-' + name + (extra ? ' ' + extra : ''), attrs: { 'aria-hidden': 'true' } });
}

function tag(t: Tag | null, extra?: string): HTMLSpanElement | null {
  if (!t) return null;
  const cls = 'f-tag' + (t.minimal ? ' f-tag-minimal' : '') + (t.tone ? ' f-tag-' + t.tone : '') + (extra ? ' ' + extra : '');
  return el('span', { cls: cls, children: [t.icon ? icon(t.icon) : null, document.createTextNode(t.text)] });
}

function small(text: string, extra?: string): HTMLSpanElement {
  return el('span', { cls: 'f-small f-muted' + (extra ? ' ' + extra : ''), text: text });
}

/** 물음 한 칸(오른쪽) — 서버가 준 가린 글 + 가린 갈래 꼬리표 + 이름 · 때 · 가린 곳 수. kinds = [{label, n}]. */
export function questionNode(question: string | undefined, line: string, kinds?: MaskedKind[]): HTMLDivElement {
  const tags = (kinds || []).map(function (k) {
    return tag({ text: k.label, tone: 'warning', minimal: true, icon: 'eye-off' });
  });
  return el('div', { cls: 'f-col f-gap4 fb-ask-q', children: [
    el('div', { cls: 'f-card f-card-compact fb-ask-q__card', children: tags.concat([
      el('span', { cls: 'fb-ask-q__text', text: question })]) }), small(line)] });
}

/** 회사 지식 근거 칩 — followed 면(연결을 따라가 찾은 지식 — 서버 evidence[].followed) 이름 끝에 ' (연결로 찾음)'. */
function knowledgeChip(c: Chip, followed: boolean): HTMLElement {
  const node = el(c.href ? 'a' : 'span', { cls: 'f-chip', attrs: { href: c.href, title: c.meta || null } });
  node.appendChild(icon('properties'));
  node.appendChild(document.createTextNode(c.name + (followed ? ' (연결로 찾음)' : '')));
  if (c.meta) node.appendChild(el('span', { cls: 'fb-chip-meta', text: ' · ' + c.meta }));
  return node;
}

function evidenceRow(data: Answer, v: AnswerView): HTMLDivElement | null {
  const chips = erpChips(data).map(function (c): HTMLElement {
    return el('span', { cls: 'f-chip', children: [icon(c.icon), document.createTextNode(c.text)] });
  }).concat(v.chips.map(function (c, i) {  // v.chips 는 data.evidence 와 같은 차례(answerView)
    return knowledgeChip(c, !!((data.evidence || [])[i] || {}).followed);
  }));
  const found = data.unknown && typeof data.found === 'number' ? small('찾은 회사 지식 ' + data.found + '개') : null;
  if (!chips.length && !found) return null;
  return el('div', { cls: 'f-row f-gap4', children: [small('근거') as HTMLElement].concat(chips, found ? [found] : []) });
}

function fixPanel(id: number, v: AnswerView): HTMLDivElement {
  const label = 'ds-ask-fix-' + id;
  return el('div', { cls: 'f-col f-gap4 fb-ask-fix', attrs: { hidden: 'hidden', 'data-fix': '1' }, children: [
    el('label', { cls: 'f-label', text: '무엇이 틀렸나요?', attrs: { for: label } }),
    el('textarea', { cls: 'f-input', attrs: { id: label, maxlength: '500', rows: '2', 'data-fix-note': '1' } }),
    el('div', { cls: 'f-row', children: [
      el('button', { cls: 'f-btn f-btn-primary f-btn-small', text: '틀린 답 신고', attrs: { type: 'button', 'data-fix-send': '1' } }),
      v.fixLink ? el('a', { cls: 'f-btn f-btn-small', text: '지식 수정', attrs: { href: v.fixLink } }) : null] })] });
}

function feedbackButtons(v: AnswerView, picked: string | null | undefined): HTMLSpanElement {
  const icons: Names = { helpful: 'tick', wrong: 'warning-sign' };
  return el('span', { cls: 'f-row f-gap4 f-push', children: v.feedback.map(function (f) {
    const on = f.value === picked;
    return el('button', { cls: 'f-btn f-btn-small' + (f.value === 'helpful' ? '' : ' f-btn-minimal') + (on ? ' is-active' : ''),
                          attrs: { type: 'button', 'data-feedback': f.value, 'aria-pressed': on ? 'true' : null },
                          children: [icons[f.value] ? icon(icons[f.value]!) : null, document.createTextNode(f.label!)] });
  }) });
}

function certaintyRow(data: Answer, v: AnswerView, display: Display | null, mine: boolean): HTMLDivElement {
  const row = el('div', { cls: 'f-row' });
  const sure = certaintyTag(data);
  if (sure) {
    row.appendChild(small('답이 맞을 가능성'));
    row.appendChild(tag({ text: sure.text, tone: sure.tone, minimal: true })!);
  }
  const basis: string[] = [];
  if (!data.unknown && data.confidence) {
    basis.push('근거: ' + (((display || {}).confidences || {})[data.confidence] || data.confidence));
  }
  if (erpChips(data).length) basis.push('주문과 방문 일정은 조회만 했습니다');
  if (basis.length) row.appendChild(small(basis.join(' · ')));
  if (mine) row.appendChild(feedbackButtons(v, data.feedback));
  return row;
}

/** 모름 답의 팀에 묻기 상자 — 물을 곳이 팀일 때만(그 밖에는 답 글이 물을 곳을 말한다). 보냈으면 '전송 완료'. */
function teamBox(data: Answer, mine: boolean): HTMLDivElement | null {
  if (!data.unknown || !data.team || !data.team_label) return null;
  const label = data.team_label;
  const sent = !!data.team_sent;
  const button = mine ? el('button', { cls: 'f-btn f-btn-small', attrs: { type: 'button', 'data-ds-ask-team-send': '1',
                                                                        disabled: sent ? 'disabled' : null },
    children: [icon(sent ? 'tick' : 'send-message'), document.createTextNode(sent ? '전송 완료' : label + '에 묻기')] }) : null;
  return el('div', { cls: 'f-callout', attrs: { 'data-ds-ask-team': '1' }, children: [
    icon('people'), el('div', { cls: 'f-grow', children: [el('div', { cls: 'f-callout-title', text: label + '에 물어보세요' }),
      el('span', { cls: 'f-small', text: '누르면 이 질문이 개인정보를 가린 상태로 ' + label + ' 직원에게 FOMS 알림으로 전달됩니다.' })] }), button] });
}

function answerFrame(data: Answer): HTMLElement {
  const erpAnswer = !data.unknown && data.kind === 'erp';
  return el('article', { cls: 'f-ai-card fb-ask-a' + (erpAnswer ? ' is-proposal' : '') + (data.unknown ? ' is-unknown' : ''),
                         attrs: { 'aria-label': data.unknown ? '답: 모름' : '답', 'data-question': data.id,
                                  'data-question-id': data.id } });
}

function answerHead(data: Answer, opts: CardOptions): HTMLDivElement {
  const head = el('div', { cls: 'f-row', children: [
    el('span', { cls: 'f-ai-mark', children: [icon('predictive-analysis'), document.createTextNode('물어보기 AI')] }),
    tag(kindTag(data))] });
  head.appendChild(small([opts.clock || clockOf(), secsLabel(opts.elapsed)].filter(Boolean).join(' · '), 'f-push'));
  return head;
}

/** 답 글 아래에 차례대로 붙는 줄 — 일정 바꾸기 안내 · 팀에 묻기 · 근거 · 부족한 지식 · 확인 중인 지식. 없는 줄은 null. */
function answerNotes(data: Answer, v: AnswerView, mine: boolean): (HTMLElement | null)[] {
  const change = data.erp && data.erp.change_asked
    ? el('div', { cls: 'f-row-nw f-small f-muted', attrs: { 'data-ds-ask-change': '1' },
                  children: [icon('lock'), document.createTextNode('방문 일정 변경은 승인 대기에서 처리됩니다')] })
    : null;
  const gap = data.unknown && data.gap
    ? el('div', { cls: 'f-row-nw f-small f-muted', attrs: { 'data-ds-ask-gap': '1' }, children: [
      icon('issue'), document.createTextNode('부족한 지식 목록에 올렸습니다. 관리자가 한 주에 한 번 모아서 확인합니다.')] })
    : null;
  const checks = v.checks
    ? el('div', { cls: 'f-row-nw f-small f-muted', children: [icon('time'), document.createTextNode(v.checks)] })
    : null;
  return [change, teamBox(data, mine), evidenceRow(data, v), gap, checks];
}

/** 답 카드 — data = POST /api/brain/chat/ask(또는 GET …/questions/<번호>)의 data.
 *  opts: {display, items, elapsed(ms), clock('HH:MM' — 없으면 지금), mine(false 면 피드백 · 팀 단추 없음)}. */
export function answerNode(data: Answer, opts: CardOptions): HTMLElement {
  const v = answerView(data, opts.display, opts.items);
  const card = answerFrame(data);
  card.appendChild(answerHead(data, opts));
  card.appendChild(el('div', { cls: 'f-quote', text: v.text }));
  const mine = opts.mine !== false;
  answerNotes(data, v, mine).forEach(function (node) { if (node) card.appendChild(node); });
  card.appendChild(certaintyRow(data, v, opts.display, mine));
  if (mine) card.appendChild(fixPanel(data.id, v));
  card.appendChild(el('p', { cls: 'fb-status', attrs: { 'data-feedback-status': '1', role: 'status' } }));
  return card;
}

function visitNode(v: ReadVisit): HTMLDivElement {
  return el('div', { cls: 'f-visit', children: [
    el('span', { cls: 'f-visit-kind', children: [el('span', { cls: 'f-tag st-' + v.st, text: v.label }),
                                                 document.createTextNode([v.day, v.time].filter(Boolean).join(' '))] }),
    el('span', { cls: 'f-muted', text: v.state })] });
}

function toolNode(t: ReadTool): HTMLLIElement {
  return el('li', { cls: 'f-row-nw', attrs: { title: t.label || null }, children: [
    icon('small-tick', 'f-i-success'), el('span', { cls: 'f-mono', text: t.name }),
    small(t.what, 'f-grow'), small(t.secs, 'f-num')] });
}

/** 옆 창 몸 채우기 — rv = readView(erp). */
export function fillRead(body: Element, rv: ReadView): void {
  clear(body);
  const kv = el('dl', { cls: 'f-kv', children: [
    el('dt', { text: '상태' }), el('dd', { children: [tag({ text: rv.stage.text, tone: rv.stage.tone })] }),
    el('dt', { text: '품목' }), el('dd', { text: rv.products || '없음' })] });
  if (rv.manager) {
    kv.appendChild(el('dt', { text: '담당 영업' }));
    kv.appendChild(el('dd', { text: rv.manager }));
  }
  if (rv.masked) {
    kv.appendChild(el('dt', { text: rv.masked }));
    kv.appendChild(el('dd', { children: [el('span', { cls: 'f-lock f-small', children: [
      icon('lock'), document.createTextNode(' 가려서 받지 않음')] })] }));
  }
  body.appendChild(el('div', { cls: 'f-col f-gap4', children: [
    el('div', { cls: 'f-row f-gap4', children: [
      el('span', { cls: 'f-type', children: [icon('cube'), document.createTextNode('ERP 주문')] }),
      tag({ text: '신규', tone: 'primary', minimal: true })] }),
    el('h2', { cls: 'f-h5', text: rv.title })] }));
  body.appendChild(kv);
  appendReadLists(body, rv);
}

/** 옆 창의 아래쪽 — 방문 · 사용한 도구 · 조회만 한다는 안내. */
function appendReadLists(body: Element, rv: ReadView): void {
  body.appendChild(el('section', { cls: 'f-col', attrs: { 'aria-label': '방문' }, children: [
    el('h3', { cls: 'f-h6', text: '방문 ' + rv.visits.length }) as HTMLElement].concat(
    rv.visits.length ? rv.visits.map(visitNode) : [small('잡힌 방문 일정이 없습니다.')]) }));
  if (rv.tools.length) {
    body.appendChild(el('section', { cls: 'f-col', attrs: { 'aria-label': '사용한 도구' }, children: [
      el('h3', { cls: 'f-h6', text: '사용한 도구' }), el('ol', { cls: 'f-col f-gap4', children: rv.tools.map(toolNode) })] }));
  }
  body.appendChild(el('div', { cls: 'f-callout f-callout-primary', children: [icon('lock'), el('div', {
    cls: 'f-small', text: "주문과 방문 일정은 조회만 합니다. 일정을 바꾸려면 '방문 옮기기' 업무 제안이 승인 대기로 올라갑니다." })] }));
}
