/**
 * 승인 대기 옆 창 '제안 자세히'.
 *
 * 차례: 머리(AI 직원 · 닫기) · 할 일 꼬리표 · 제목 · 때 · 이유 · 근거 · 바뀌는 칸 표 · 승인하면 차례로(API 의 steps 그대로 —
 * 시공 팀 · 인원 글은 서버도 이 파일도 만들지 않는다) · 2주 승인율 · 넣을 값 칸(고쳐서 승인) · 사유 · [승인] [고쳐서 승인]
 * [나중에] · 거절 까닭 칩. mode 'link' 면 [승인] 대신 [주문에서 처리]. 폰에서 승인할 수 없는 할 일은 폰에서 결정 단추 대신 안내.
 * 이미 처리된 제안(답의 done — 실행됨 · 거절 · 기한 지남 …)은 결정 단추 · 거절 칩 · 주문 바뀜 경고 없이 '이미 처리된 제안이에요'
 * (결과 · 누가 · 언제)만(폰 알림 주소 ?proposal= 로 다시 열 때). 글은 textContent 만 · 인라인 스타일 없음
 * (승인율 막대 너비만 style.setProperty).
 */

import { el } from '../shell/dom';
import { icon } from '../shell/icon';
import { BASE_CHANGED, button, chip, decideNode, mark, phoneOk, rejectBox, statusLine } from './erp-card';
import { block, form, missingParams, reasonBox, refresh } from './erp-form';
import type { ErpCtx, ErpDetail } from './erp-types';

const NOTICE_HEAD = '손님 알림톡';  // 손님에게 나가는 알림톡 줄의 머리(서버 views.NOTICE_HEAD 와 같은 글)

function head(d: ErpDetail): HTMLDivElement {
  const close = button('', 'close', 'f-btn-minimal f-btn-small f-push', 'cross');
  close.setAttribute('aria-label', '제안 내용 닫기');
  return el('div', { cls: 'f-aside-head', children: [mark(d), el('span', { cls: 'f-section-title', text: '제안 내용' }), close] });
}

function title(d: ErpDetail, today: string): HTMLDivElement {
  const type = el('span', { cls: 'f-type', children: [icon('flash'), el('span', { text: 'AI 업무 제안: ' + d.action_label })] });
  const at = String(d.created_at || '');
  const when = [at.slice(0, 10) === today ? '오늘 ' + at.slice(11, 16) : at, d.source_label].filter(Boolean).join(', ');
  return el('div', { cls: 'f-col f-gap4', children: [el('span', { cls: 'f-row f-gap4', children: [type,
    el('span', { cls: 'f-tag f-tag-minimal f-tag-primary', text: '신규' })] }),
    el('h2', { cls: 'f-h5', text: d.title }), el('span', { cls: 'f-small f-muted', text: when })] });
}

function changes(d: ErpDetail): HTMLDivElement {
  const body = el('tbody');
  (d.changes || []).forEach(function (row) {
    body.appendChild(el('tr', { children: [el('th', { cls: 'f-td-nw f-muted', text: row.field, attrs: { scope: 'row' } }),
      el('td', { cls: 'f-td-nw', text: row.before }), el('td', { cls: 'f-strong', text: row.after })] }));
  });
  const head = el('thead', { children: [el('tr', { children: ['항목', '변경 전', '변경 후'].map(function (t) {
    return el('th', { text: t, attrs: { scope: 'col' } });
  }) })] });
  return el('div', { cls: 'f-section fb-erp-diff', children: [el('table', { cls: 'f-table f-table-compact', children: [head, body] })] });
}

function steps(d: ErpDetail): HTMLDivElement {
  const list = el('ol', { cls: 'f-col f-gap4 f-small' });
  (d.steps || []).forEach(function (text, i) {
    list.appendChild(el('li', { cls: 'f-row-nw', children: [el('span', { cls: 'f-tag f-tag-minimal f-tag-round', text: i + 1 }),
      el('span', { text: text })] }));
  });
  const why = el('span', { cls: 'f-why fb-erp-why-line', children: [icon('automatic-updates'),
    el('span', { text: '승인하면 FOMS의 해당 기능이 그대로 실행되고, 처리 기록이 남습니다.' })] });
  return block('승인하면 처리되는 순서', [list, why]);
}

/** 기간 글 — 14일은 '2주', 그 밖은 'N일'. */
function days(n: number | undefined): string {
  const value = Number(n) || 14;
  return value % 7 === 0 ? (value / 7) + '주' : value + '일';
}

/** 이미 처리된 제안 — 결과 한 줄 · 누가 · 언제(단추 없음). */
function done(info: NonNullable<ErpDetail['done']>): HTMLDivElement {
  const line = el('span', { cls: 'f-small', text: info.label + (info.by ? ', ' + info.by : '') + (info.at ? ', ' : '') });
  if (info.at) line.appendChild(el('span', { cls: 'f-num fb-erp-when', text: info.at }));  // 날짜 · 시간은 한 덩어리
  return el('div', { cls: 'f-callout f-callout-primary fb-erp-done', attrs: { 'data-erp-done': info.status }, children: [
    icon('info-sign'), el('div', { cls: 'f-col f-gap4', children: [el('span', { cls: 'f-strong', text: '이미 처리된 제안입니다' }),
      line] })] });
}

function rate(d: ErpDetail): HTMLDivElement {
  const r = d.rate || {};
  const pct = r.pct === null || r.pct === undefined ? null : Number(r.pct);
  const bar = el('span', { cls: 'f-progress f-progress-success', attrs: { role: 'img', 'aria-label': '승인율 ' + (pct === null ? '없음' : pct + '%') } });
  const fill = el('span');
  if (pct !== null) fill.style.setProperty('width', Math.max(0, Math.min(100, pct)) + '%');
  bar.appendChild(fill);
  bar.hidden = pct === null;
  return el('div', { cls: 'f-card f-card-compact f-col', children: [el('div', { cls: 'f-row', children: [
    el('span', { cls: 'f-small', text: (d.agent_label || 'AI') + '의 ' + d.action_label + ' ' + days(r.days) + ' 승인율' }),
    el('span', { cls: 'f-strong f-num f-push', text: pct === null ? '아직 처리한 건 없음' : pct + '%' })] }), bar] });
}

function decideRow(d: ErpDetail, phoneBlocked: boolean): HTMLDivElement {
  const row = el('div', { cls: 'f-row fb-erp-decide' });  // 승인 · 고쳐서 승인 · 나중에 한 줄(간격 4px)
  if (phoneBlocked) {
    row.appendChild(el('p', { cls: 'f-help', text: '이 제안은 PC에서 승인해 주세요.' }));
  } else {
    const main = decideNode(d, '');
    if (main) row.appendChild(main);
    if (d.mode === 'run' && (d.params || []).length) row.appendChild(button('수정 후 승인', 'edit', '', 'edit'));
  }
  if (!d.snoozed) row.appendChild(button('보류', 'snooze', 'f-btn-minimal', 'time'));  // 이미 접은 제안에는 할 일이 없다
  return row;
}

function decide(d: ErpDetail, ctx: ErpCtx): HTMLDivElement {
  const col = el('div', { cls: 'f-col' });
  const phoneBlocked = ctx.phone && !phoneOk(d);
  const needs = missingParams(d, null).length > 0;
  if (d.mode === 'run' && !phoneBlocked) col.appendChild(form(d, ctx.today, needs));
  const reason = d.mode === 'run' && !phoneBlocked ? reasonBox(d) : null;
  if (reason) col.appendChild(reason);
  col.appendChild(el('p', { cls: 'f-help', attrs: { 'data-erp-missing': '1' } }));
  col.appendChild(decideRow(d, phoneBlocked));
  col.appendChild(el('span', { cls: 'f-h6 fb-erp-reject-title', text: '거절 사유를 하나 누르면 바로 거절됩니다' }));
  col.appendChild(rejectBox(ctx.rejectCodes));
  col.appendChild(el('span', { cls: 'f-help', text: '거절 사유는 ' + (d.agent_label || 'AI') + '가 다음 제안을 만들 때 참고합니다. 같은 제안은 다시 올라오지 않습니다.' }));
  col.appendChild(statusLine());
  return col;
}

function asideBody(d: ErpDetail, ctx: ErpCtx): HTMLDivElement {
  const body = el('div', { cls: 'f-aside-body', children: [title(d, ctx.today)] });
  if (d.reason) body.appendChild(block('이유', [el('p', { text: d.reason })]));
  if ((d.evidence || []).length) {
    body.appendChild(block('근거', [el('div', { cls: 'f-row f-gap4', children: d.evidence!.map(function (e) { return chip(e); }) })]));
  }
  if (d.done) body.insertBefore(done(d.done), body.firstChild);
  if (d.base_changed && !d.done) body.appendChild(el('p', { cls: 'f-small fb-erp-warn', text: BASE_CHANGED }));
  body.appendChild(block('바뀌는 항목', [changes(d)]));
  if ((d.steps || []).length && !d.done) body.appendChild(steps(d));
  body.appendChild(rate(d));
  if (!d.done) body.appendChild(decide(d, ctx));
  else body.appendChild(statusLine());
  return body;
}

/** 옆 창 내용 — d 는 GET /proposals/<번호> 답. */
export function build(d: ErpDetail, ctx: ErpCtx): HTMLDivElement {
  const node = el('div', { cls: 'f-col fb-erp-aside', attrs: { 'data-erp-aside': d.id } });
  node.appendChild(head(d));
  node.appendChild(asideBody(d, ctx));
  refresh(node, d);
  return node;
}

/** 승인하면 손님에게 나가는데 카드 칸에는 안 보이는 알림톡 줄('승인하면 차례로' — 지금 주문으로 계산한 steps) — 없으면 ''.
 *  알림톡 보내기 할 일은 카드 칸이 곧 알림톡이라 ''. 서버에서는 views.hidden_notice 가 원본이다(같은 머리 글로 가른다). */
export function notice(d: ErpDetail): string {
  if (String(d.field || '').indexOf(NOTICE_HEAD) === 0) return '';
  return (d.steps || []).filter(function (t) { return String(t).indexOf(NOTICE_HEAD) === 0; })[0] || '';
}
