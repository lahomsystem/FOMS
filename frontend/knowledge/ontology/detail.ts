/**
 * 온톨로지 화면 가운데의 상세. 서버에서 받은 값으로 화면 요소 목록을 만든다.
 *
 * - 지식 유형: 머리 · 수 · 표준 이름 · '지식 목록에서 보기' · 작은 탭(속성 · 연결 · 예시 · 질문).
 * - ERP 정보 종류: 머리 · 원본 자리 · 연결된 항목 · 작은 탭(개요 · 속성 · 연결 · 업무 · 질문). '지금 있는 항목'은 서버가 준 값 그대로 보인다.
 * - 정의: 연결 종류 · 업무 종류 · 동작 종류 · 점검 질문 전체 표.
 * - 질문 칸: 쓸 수 있는 사람이면 채울 수 있는 모자란 줄에 '문장으로 채우기' 링크가 붙는다.
 * 고르는 단추에는 data-onto-kind · data-onto-id 를 달고, 누르는 일은 main.ts 가 받는다.
 */

import type { Display } from '../lib/types';
import { el } from '../shell/dom';
import { details, plain } from '../shell/words';
import { cell, crumbs as kitCrumbs, emptyLine, header, icon, section, small, table, tabs, tag } from './kit';
import type { Cq, CqRow, Erp, ErpActionRow, ErpDetail, ErpSource, LinkNeed, Need, PropRow, Summary, TypeDetail } from './types';
import {
  BASIS, DATATYPES, STAGES, accessTone, cardinalityText, endsText, erpMeta, examLine, fillHref, fillable, levelTone,
  linkChip as linkChipText, rangeText, requiredText, stateOf, stateSummary, typeSub, whereIcon
} from './view';
import type { FillKinds } from './view';

/** 문장으로 고치기를 쓸 수 있는 사람에게만 있다. */
export interface Fill {
  url: string;
  kinds: FillKinds;
}

/** 상세를 그릴 때 쓰는 화면 값. */
export interface DetailCtx {
  display: Display;
  summary: Summary;
  itemBase: string;
  pageUrl: string;
  fill: Fill | null;
}

const NEW = function () { return tag('신규', 'primary'); };

/** 흰 칸에 담기(표 · 빈 줄 · 목록). */
function boxed(node: Node, more?: Node | null) {
  return el('section', { cls: 'f-section', children: [node, more || null] });
}

function tr(cells: HTMLElement[], attrs?: Record<string, string>) {
  return el('tr', { attrs: attrs || undefined, children: cells });
}

function crumbs(group: string, label: string) {
  return kitCrumbs([{ text: '온톨로지', kind: 'home' }, { text: group }, { text: label }]);
}

function needChip(need: Need) {
  if (need.have) return tag(need.label + ' 있음', 'success');
  return need.erp ? tag(need.label + ': ERP 연결 시 해결', 'primary') : tag(need.label + ' 없음', 'danger');
}

/** 연결 칩. '「필요」 연결 2줄' · '「필요」 연결 아직 없음' 처럼 그 질문이 쓰는 지식끼리 센 수를 보인다. */
function linkChip(link: LinkNeed) {
  return tag(linkChipText(link), link.have ? 'success' : 'danger');
}

/** 지금 상태 칸 — 상태 꼬리표(넷 다 다른 색) + 그 아래 작은 글 한 줄(시험 몇 문제 중 몇 맞음 · 사람이 정함 안내). */
function stateCell(row: CqRow) {
  const st = stateOf(row);
  return el('td', { cls: 'f-td-nw', children: [tag(st.text, st.tone), small(examLine(row), 'fb-block')] });
}

/** 질문 칸. 채울 수 있는 모자란 줄이면 질문 글 뒤에 '문장으로 채우기' 를 붙인다(쓸 수 있는 사람만).
 *  폭이 남는 질문 칸에 이어 두어야 표 폭과 줄 높이가 거의 그대로다. 좁은 '필요한 지식' 칸에 두면 그 칸이 넓어져
 *  화면을 110% 로 키웠을 때 표가 카드 모습으로 바뀐다. */
function questionCell(row: CqRow, fill?: Fill | null) {
  if (!fill || !fillable(row, fill.kinds)) return cell(row.question);
  return el('td', { children: [el('span', { text: row.question }), document.createTextNode(' '),
                               el('a', { cls: 'fb-onto-link fb-onto-fill', text: '문장으로 채우기',
                                                                        attrs: { href: fillHref(fill.url, row.id), 'data-ds-onto-fill': row.id } })] });
}

/** 점검 질문 표. ids 를 주면 그 질문만 보인다. */
export function cqTable(cq: Cq, ids: string[] | null, fill?: Fill | null) {
  const rows = (cq.rows || []).filter(function (row) { return !ids || ids.indexOf(row.id) >= 0; });
  if (!rows.length) return emptyLine('이 종류가 필요한 점검 질문이 없습니다.');
  return table(['번호', '영역', '질문', '답의 근거', '필요한 지식', '지금 상태'], rows.map(function (row) {
    const chips = row.needs!.map(needChip).concat(row.human ? [] : (row.links || []).map(linkChip));  // 담당자가 판단하는 줄에는 연결 칩이 없다
    return tr([cell(row.id, 'f-mono f-td-nw'), cell(row.domain, 'f-td-nw'), questionCell(row, fill),
               cell(BASIS[row.basis!] || row.basis, 'f-td-nw'),
               el('td', { children: [el('span', { cls: 'f-row f-gap4', children: chips })] }), stateCell(row)]);
  }));
}

function fill(prop: PropRow) {
  return el('td', { cls: 'f-td-nw', children: [
    el('meter', { cls: 'fb-onto-meter', attrs: { min: 0, max: Math.max(prop.total, 1), value: prop.filled,
                                                 'aria-label': prop.label + ' 입력 현황' } }),
    small(' ' + prop.filled + ' / ' + prop.total)] });
}

function typePropsTable(data: TypeDetail) {
  if (!data.props.length) return emptyLine('이 종류에는 아직 정해진 속성이 없습니다. 형식만 검사합니다.');
  return table(['속성', '값의 종류', '필수', '단위와 범위', '선택할 수 있는 값', '뜻', '입력 현황'], data.props.map(function (p) {
    return tr([cell(p.label, 'f-td-nw f-strong'), cell(DATATYPES[p.datatype] || p.datatype, 'f-td-nw'),
               cell(requiredText(p), 'f-td-nw'), cell(rangeText(p)),
               cell(p.choices.map(function (c) { return c.label; }).join(', ')), cell(plain(p.standard)), fill(p)]);
  }));
}

function typeLinksTable(ctx: DetailCtx, data: TypeDetail) {
  if (!data.links.length) return emptyLine('이 종류에 허용된 연결이 없습니다.');
  return table(['방향', '연결', '상대 종류', '허용 개수', '현재 수'], data.links.map(function (link) {
    return tr([cell(link.direction === 'out' ? '나가는 연결' : '들어오는 연결', 'f-td-nw'), cell(link.label + ' (' + link.phrase + ')'),
               cell(endsText(ctx.display, ctx.summary.group_labels, link.ends)), cell(cardinalityText(link)),
               cell(String(link.count), 'f-td-num')]);
  }));
}

function examplesList(ctx: DetailCtx, data: TypeDetail) {
  if (!data.examples.length) return emptyLine('아직 이 종류의 지식이 없습니다.');
  return el('ul', { cls: 'f-col f-gap4 fb-onto-list', children: data.examples.map(function (item) {
    return el('li', { children: [el('a', { text: item.name, attrs: {
      href: ctx.itemBase + String(item.key).split('/').map(encodeURIComponent).join('/') } })] });
  }) });
}

/** 지식 유형 상세. */
export function knowledgeType(ctx: DetailCtx, data: TypeDetail) {
  const open = el('a', { cls: 'f-btn f-btn-small', attrs: { href: ctx.pageUrl + '?tab=table&type=' + encodeURIComponent(data.type) },
                       children: [icon('th'), document.createTextNode('지식 목록에서 보기')] });
  const head = el('header', { cls: 'f-col', children: [
    header({ typeText: '지식 종류', typeIcon: 'lightbulb', title: data.label,
                 tags: [tag(plain(data.standard), ''), el('span', { cls: 'f-push', children: [open] })].filter(function (_, i) { return i > 0 || plain(data.standard) !== '—'; }) }),
    el('div', { cls: 'f-row f-small f-muted', text: typeSub(data) }),
    details(([['지식 종류 이름', data.type], ['표준 이름', data.standard]] as [string, string | undefined][]).concat(
      data.props.map(function (p) { return ['속성 ' + p.label, p.standard] as [string, string]; }),
      data.links.map(function (l) { return ['연결 ' + l.label, l.standard] as [string, string]; })))] });
  return [crumbs('지식 유형', data.label), head].concat(tabs([
    { key: 'props', label: '속성 ' + data.props.length, nodes: [boxed(typePropsTable(data))] },
    { key: 'links', label: '연결 ' + data.links.length, nodes: [boxed(typeLinksTable(ctx, data))] },
    { key: 'examples', label: '예시', nodes: [boxed(examplesList(ctx, data))] },
    { key: 'cq', label: '질문 ' + data.cq.length, nodes: [boxed(cqTable(ctx.summary.cq!, data.cq, ctx.fill))] }], 'props'));
}

function erpPropsSection(detail: ErpDetail) {
  const body = detail.props.length ? table(['속성 이름', '값 형식', '읽기와 쓰기'], detail.props.map(function (p) {
    return tr([cell(p.name, 'f-td-nw f-strong'), cell(el('span', { cls: 'f-small', text: p.shape }), 'f-td-nw'),
               el('td', { children: [
                 el('span', { cls: 'f-row-nw f-gap4', children: [tag(p.access_label, accessTone(p.access)),
                                                                 p.via ? small(p.via) : null] }),
                 p.note ? small(p.note, 'fb-block') : null] })],
      { 'data-onto-prop': p.key });
  })) : el('div', { cls: 'f-section-body', children: [emptyLine('지금은 속성 표 없이 원본 위치만 보여 줍니다. 원본 위치는 아래 자세히(관리용)에서 볼 수 있습니다.'),
                                                            details([['원본 위치', (detail.source || {} as ErpSource).text]])] });
  const more = details(detail.props.map(function (p) { return [p.name, p.column]; }));
  return section('속성', [el('span', { cls: 'f-section-sub', text: '지금 FOMS에 있는 항목에 이름만 붙여 읽습니다' })], body, more);
}

function erpActionRows(actions: ErpActionRow[], withTarget: boolean) {
  return actions.map(function (a) {
    const cells = [cell(a.label, 'f-strong')];  // 긴 이름은 낱말 단위로 줄을 바꾼다(110 ~ 130% 에서도 네 칸이 다 보이게)
    if (withTarget) cells.push(cell(a.target_label));
    return tr(cells.concat([
      el('td', { children: [el('span', { cls: 'fb-block', text: a.wraps_label || a.label })] }),
      cell(tag(a.level_label, levelTone(a)), 'f-td-nw'),
      el('td', { children: [el('span', { cls: 'f-row-nw f-small', children: [
        icon(whereIcon(a.where), 'f-i-muted'), el('span', { text: a.where })] })] })]));
  });
}

function erpActionsSection(actions: ErpActionRow[], withTarget: boolean) {
  const legend = [NEW(), el('span', { cls: 'f-section-sub', text: '새 기능을 만들지 않고 지금 있는 기능에 이름을 붙여 씁니다' }),
                small('0 읽기만 · 1 초안 · 2 제안 · 직원만', 'f-push fb-onto-legend')];
  const heads = ['업무'].concat(withTarget ? ['대상'] : [], ['사용하는 기존 기능', 'AI 자율 수준', '승인 방법']);
  const body = actions.length ? table(heads, erpActionRows(actions, withTarget))
                            : el('div', { cls: 'f-section-body', children: [emptyLine('이 정보에 연결된 업무가 없습니다.')] });
  return section('업무 종류', legend, body, details(actions.map(function (a) { return [a.label, a.wraps_code]; })));
}

function erpLinksTable(detail: ErpDetail) {
  if (!detail.links.length) return emptyLine('연결된 정보가 없습니다.');
  return table(['방향', '연결', '상대 종류'], detail.links.map(function (l) {
    return tr([cell(l.direction === 'out' ? '나가는 연결' : '들어오는 연결', 'f-td-nw'), cell(l.rel),
               el('td', { children: [el('button', { cls: 'fb-onto-link', text: l.label,
                                                    attrs: { type: 'button', 'data-onto-kind': 'erp', 'data-onto-id': l.type } })] })]);
  }));
}

function erpHead(ctx: DetailCtx, detail: ErpDetail) {
  const tags = [NEW(), tag('원본: FOMS에 이미 있는 정보', '', { icon: 'th' })];
  if (detail.actions.length) tags.push(tag('변경은 업무로만', 'warning', { icon: 'lock' }));
  if (detail.hidden) tags.push(tag('AI에게 보내지 않음', 'warning', { icon: 'eye-off' }));
  const meta = el('div', { cls: 'f-row f-small f-muted' });
  erpMeta(detail).forEach(function (part, i) {
    if (i) meta.appendChild(el('span', { text: '·', attrs: { 'aria-hidden': 'true' } }));
    meta.appendChild(el('span', { text: part }));
  });
  const types: Record<string, string> = {};
  ((ctx.summary.erp || {} as Partial<Erp>).types || []).forEach(function (t) { types[t.type] = String(t.icon || '').replace(/^i-/, ''); });
  let chips: HTMLElement[] = detail.links.map(function (l) {
    return el('button', { cls: 'f-chip fb-onto-chip', attrs: { type: 'button', 'data-onto-kind': 'erp', 'data-onto-id': l.type },
                          children: [icon(types[l.type] || 'cube'), document.createTextNode(l.label)] });
  });
  const rows = [header({ typeText: 'ERP 정보 종류', typeIcon: detail.icon.replace(/^i-/, '') || 'cube', title: detail.label,
                           tags: tags }), meta, details([['정보 종류 이름', detail.type], ['원본 표', (detail.source || {} as ErpSource).table],
                                                                                  ['읽는 방법', detail.read_note]])];
  const known = (detail.knowledge || []).map(function (k) {
    return el('button', { cls: 'f-chip fb-onto-chip', attrs: { type: 'button', 'data-onto-kind': 'type', 'data-onto-id': k.type },
                          children: [icon('lightbulb'), document.createTextNode(k.label)] });
  });
  if (known.length) chips = chips.concat([small('관련 지식')], known);
  if (chips.length) rows.push(el('div', { cls: 'f-row f-gap4', children: [small('연결된 항목')].concat(chips) }));
  return el('header', { cls: 'f-col', children: rows });
}

/** ERP 정보 종류 상세. */
export function erpType(ctx: DetailCtx, detail: ErpDetail) {
  return [crumbs('ERP 정보 종류', detail.label), erpHead(ctx, detail)].concat(tabs([
    { key: 'overview', label: '개요', nodes: [erpPropsSection(detail), erpActionsSection(detail.actions, false)] },
    { key: 'props', label: '속성 ' + detail.props.length, nodes: [erpPropsSection(detail)] },
    { key: 'links', label: '연결 ' + detail.links.length, nodes: [boxed(erpLinksTable(detail))] },
    { key: 'actions', label: '업무 ' + detail.actions.length, nodes: [erpActionsSection(detail.actions, false)] },
    { key: 'cq', label: '질문 ' + detail.cq.length, nodes: [boxed(cqTable(ctx.summary.cq!, detail.cq, ctx.fill))] }], 'overview'));
}

function plainHead(title: string, sub: string) {
  return el('header', { cls: 'f-col', children: [el('h1', { cls: 'f-h3', text: title }), sub ? small(sub) : null] });
}

/** 정의 화면. 연결 종류 · 업무 종류 · 동작 종류 · 점검 질문 전체 가운데 하나. */
export function definition(ctx: DetailCtx, kind: string): HTMLElement[] {
  const s = ctx.summary;
  if (kind === 'links') {
    return [kitCrumbs([{ text: '온톨로지', kind: 'home' }, { text: '연결 종류' }]), plainHead('연결 종류', '지식과 지식을 연결하는 방법입니다. 정해진 종류끼리만 연결할 수 있습니다.'),
            boxed(table(['연결', '시작 종류', '끝 종류', '현재 수'], s.links!.map(function (link) {
              return tr([cell(link.label + (link.open ? '' : ' (허용된 종류 없음)'), 'f-strong'),
                         cell(endsText(ctx.display, s.group_labels, link.from)),
                         cell(endsText(ctx.display, s.group_labels, link.to)), cell(String(link.count), 'f-td-num')], { 'data-onto-link': link.kind });
            })), details(s.links!.map(function (link) { return [link.label, link.standard]; })))];
  }
  if (kind === 'erp_actions' && s.erp) {
    return [kitCrumbs([{ text: '온톨로지', kind: 'home' }, { text: '업무 종류' }]), plainHead('업무 종류', '주문 정보를 바꾸는 일은 여기 있는 업무로만 합니다.'),
            erpActionsSection(s.erp.actions, true)];
  }
  if (kind === 'actions') {
    return [kitCrumbs([{ text: '온톨로지', kind: 'home' }, { text: '동작 종류' }]),
            plainHead('동작 종류', '사람이 승인하는 동작과 AI가 자동으로 하는 동작입니다. 회사 지식을 바꾸는 일은 이 동작으로만 합니다.'),
            boxed(table(['동작', '단계', '담당', '하는 일'], s.actions!.map(function (a) {
              return tr([cell(a.label, 'f-strong'), cell(STAGES[a.stage] || a.stage), cell(a.agent ? 'AI(자동)' : '사람'),
                         cell(a.summary)]);
            })))];
  }
  return [kitCrumbs([{ text: '온톨로지', kind: 'home' }, { text: '점검 질문' }]),
          plainHead('점검 질문', 'AI가 답할 수 있어야 하는 질문입니다. ' + stateSummary(s.cq)),
          boxed(cqTable(s.cq!, null, ctx.fill))];
}
