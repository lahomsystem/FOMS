/**
 * 온톨로지 화면의 '지식 연결 현황'(관리자만). 상담에서 배운 지식이 생긴 그날 다른 지식과 연결됐는지를 표 둘로 그린다.
 *
 * - 표 1: 평소 · AI가 바로 반영 / 평소 · 사람이 승인 / 한꺼번에 들어온 묶음 / 옛 지식. 새 지식 수 · 그날 연결 수 · 비율.
 *   0개인 줄은 숨긴다.
 * - 표 2: 낮 연결을 켜기 전과 켠 뒤의 비교. 서버가 그 값을 주지 않으면 통째로 숨긴다. 켠 뒤 사람이 승인한 지식이 30개가
 *   안 되면 '30개가 되면 효과를 판정합니다' 한 줄을 붙인다.
 * 서버를 읽는 일은 main.ts 가 한다. 여기서는 받은 값을 글과 화면 요소로 바꾸기만 한다.
 */

import { el } from '../shell/dom';
import { cell as kitCell, crumbs, emptyLine, section, table } from './kit';

/** 새로 생긴 지식 수와 그날 연결한 수. */
export interface LinkCell {
  new?: number;
  linked?: number;
  pct?: number | null;
}

/** 서버가 준 연결 현황. 만든 주체별로 나뉘어 온다. */
export interface Linking {
  unlinked?: number | null;
  same_day_split?: Record<string, Record<string, LinkCell>>;
  day_link_effect?: Record<string, Record<string, { before?: LinkCell; after?: LinkCell }>>;
}

const MAKER = 'agent:cs_handoff_learning';
const ENOUGH = 30;
const SPLIT = [['steady_auto', '평소 · AI가 바로 반영'], ['steady_human', '평소 · 사람이 승인'],
             ['batch', '한꺼번에 들어온 묶음'], ['old', '옛 지식(11월 27일 전)']];
const LANES = [['human', '사람이 승인한 지식'], ['auto', 'AI가 바로 반영한 지식(비교)']];

function count(value: unknown): number {
  const n = Number(value);
  return isNaN(n) ? 0 : n;
}

export function pctText(pct: unknown): string {
  return pct === null || pct === undefined || isNaN(Number(pct)) ? '—' : Number(pct) + '%';
}

/** 표 1 줄. '평소' 두 줄은 늘 보이고(안내 글 '위 두 줄'), 묶음 · 옛 지식은 0개면 뺀다.
 *  네 줄 모두 0개(또는 칸 없음)면 빈 목록. */
export function splitRows(linking: Linking | null | undefined) {
  const split = ((linking || {} as Linking).same_day_split || {})[MAKER] || {};
  const rows = SPLIT.map(function (pair) {
    const cell: LinkCell = split[pair[0]!] || {};
    return { key: pair[0]!, label: pair[1]!, total: count(cell.new), linked: count(cell.linked), pct: pctText(cell.pct) };
  });
  if (!rows.some(function (row) { return row.total > 0; })) return [];
  return rows.filter(function (row) { return row.total > 0 || row.key.indexOf('steady_') === 0; });
}

/** '53개 중 0개(0%)'. 새 지식이 없으면 '0개'. */
export function effectText(cell: LinkCell | null | undefined): string {
  const c: LinkCell = cell || {};
  if (!count(c.new)) return '0개';
  return count(c.new) + '개 중 ' + count(c.linked) + '개' + (c.pct === null || c.pct === undefined ? '' : '(' + Number(c.pct) + '%)');
}

/** 표 2 줄. 서버 칸이 없거나 두 기간 모두 0개인 줄은 뺀다(줄이 없으면 표를 숨긴다). */
export function effectRows(linking: Linking | null | undefined) {
  const effect = ((linking || {} as Linking).day_link_effect || {})[MAKER];
  if (!effect) return [];
  return LANES.map(function (pair) {
    const lane = effect[pair[0]!] || {};
    return { key: pair[0]!, label: pair[1]!, total: count((lane.before || {} as LinkCell).new) + count((lane.after || {} as LinkCell).new),
             before: effectText(lane.before), after: effectText(lane.after) };
  }).filter(function (row) { return row.total > 0; });
}

/** 켠 뒤 사람이 승인한 지식 수가 30개 미만일 때만 안내 한 줄(표 2 가 없으면 빈 글). */
export function waitLine(linking: Linking | null | undefined): string {
  const effect = ((linking || {} as Linking).day_link_effect || {})[MAKER];
  if (!effect || !effectRows(linking).length) return '';
  const now = count(((effect.human || {} as { after?: LinkCell }).after || {} as LinkCell).new);
  return now < ENOUGH ? '켠 뒤 지식이 ' + ENOUGH + '개가 되면 효과를 판정합니다. 지금은 ' + now + '개입니다.' : '';
}

/** '지금 연결 안 된 지식은 12개입니다.' 값이 없으면 빈 글. */
export function unlinkedLine(linking: Linking | null | undefined): string {
  const n = (linking || {} as Linking).unlinked;
  return n === null || n === undefined || isNaN(Number(n)) ? '' : '지금 연결 안 된 지식은 ' + Number(n) + '개입니다.';
}

function note(text: string) {
  return el('p', { cls: 'f-small f-muted', text: text });
}

function row(cells: HTMLElement[]) {
  return el('tr', { children: cells });
}

function splitTable(split: ReturnType<typeof splitRows>) {
  if (!split.length) return emptyLine('최근 30일 안에 상담에서 배운 지식이 없습니다.');
  return table(['구분', '새 지식', '그날 연결', '비율'], split.map(function (r) {
    return row([kitCell(r.label, 'f-strong'), kitCell(String(r.total), 'f-td-num'), kitCell(String(r.linked), 'f-td-num'),
                kitCell(r.pct, 'f-td-num')]);
  }));
}

function effectNodes(linking: Linking, effect: ReturnType<typeof effectRows>) {
  const nodes: HTMLElement[] = [section('낮 연결을 켠 효과 · 12월 12일부터', [], table(['구분', '켜기 전(11.27~12.11)', '켠 뒤(12.12~)'],
    effect.map(function (r) { return row([kitCell(r.label, 'f-strong'), kitCell(r.before), kitCell(r.after)]); })))];
  nodes.push(note('낮 연결은 사람이 승인한 지식만 연결합니다. 아랫줄은 낮 연결과 상관없어 비교용입니다.'));
  if (waitLine(linking)) nodes.push(note(waitLine(linking)));
  return nodes;
}

/** 가운데 상세. 길 표시 · 제목 · 흰 칸의 표 둘 · 안내 글. */
export function renderLinking(linking: Linking): HTMLElement[] {
  const split = splitRows(linking);
  const effect = effectRows(linking);
  const head = el('header', { cls: 'f-col', children: [el('h1', { cls: 'f-h3', text: '지식 연결 현황' }),
    note('새 지식이 생긴 그날 다른 지식과 연결됐는지 봅니다.'), unlinkedLine(linking) ? note(unlinkedLine(linking)) : null] });
  const nodes: HTMLElement[] = [crumbs([{ text: '온톨로지', kind: 'home' }, { text: '지식 연결 현황' }]), head];
  nodes.push(section('AI가 상담에서 배운 지식 · 최근 30일', [], splitTable(split)));
  if (split.some(function (r) { return r.key === 'batch' || r.key === 'old'; })) {
    nodes.push(note('평소 실력은 위 두 줄로 봅니다.'));
  }
  if (effect.length) nodes.push(...effectNodes(linking, effect));
  return nodes;
}
