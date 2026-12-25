/**
 * 온톨로지 화면의 순수 계산. DOM 은 만지지 않는다.
 *
 * 주소의 고른 것(?kind=&id=), 왼쪽 목록 값, 유형 · ERP 물건 상세 글, 점검 질문의 상태 · 점수 · 채우기 주소를 만든다.
 */

import type { Display, Names } from '../lib/types';
import type { Cq, CqRow, ErpDetail, ExamMark, LinkEnd, LinkNeed, Pick, PropRow, Summary, TypeDetail, TypeLinkRow } from './types';

/** 왼쪽 목록 한 벌. */
export interface NavModel {
  kinds: number;
  groups: { key: string; label: string; count: number; types: { type: string; label: string; count: number }[] }[];
  erp: { type: string; label: string; sub: string; icon: string }[] | null;
  defs: { kind: string; label: string; icon: string; count: string }[];
}

/** 점검 점수 칸의 값. */
export interface Score {
  text: string;
  answered: number;
  total: number;
  before: number | null;
  change: string;
  help: string;
}

/** 아직 못 푸는 질문 한 줄. */
export interface Fail {
  id: string;
  question: string;
  missing: { label: string; erp: boolean }[];
  erpFix: boolean;
}

/** 문장으로 채울 수 있는 유형과 연결 종류. */
export interface FillKinds {
  types?: string[];
  links?: string[];
}


const KINDS = ['type', 'erp', 'links', 'actions', 'erp_actions', 'cq', 'linking'];
export const DATATYPES: Names = { text: '문자', int: '숫자', number: '숫자', date: '날짜', datetime: '날짜와 시간', enum: '하나 선택', list: '목록' };
export const BASIS: Names = { rule: '규칙', calculator: '견적 계산기', order_data: '주문 정보', photo: '사진', human_judgment: '담당자 판단' };
export const STAGES: Names = { propose: '제안', decide: '결정' };
/** 읽기 · 쓰기 갈래 → 꼬리표 색(읽기만은 옅은 회색 — 상태 배지가 아니라 갈래 표). */
const ACCESS_TONES: Names = { read: '', action: 'primary', link: 'primary', person: 'warning', masked: 'warning', money: 'danger' };
const WHERE_ICONS: Names = { '휴대폰 승인': 'mobile-phone', 'PC 승인': 'panel-stats', '사장님이 PC에서 처리': 'shield', '주문 화면에서 처리': 'link' };

function text(value: unknown): string {
  return value === null || value === undefined ? '' : String(value);
}

/** 주소 글(?kind=&id=) → {kind, id} — 모르는 갈래 · 빈 값이면 null. */
export function pickFromQuery(search: string | null | undefined): Pick | null {
  const params = new URLSearchParams(text(search).replace(/^\?/, ''));
  const kind = params.get('kind') || '';
  const id = (params.get('id') || '').slice(0, 60);
  if (KINDS.indexOf(kind) < 0) return null;
  if ((kind === 'type' || kind === 'erp') && !id) return null;
  return { kind: kind, id: kind === 'type' || kind === 'erp' ? id : 'all' };
}

/** {kind, id} → 주소 글('tab=onto&kind=…&id=…'). */
export function pickQuery(pick: Pick): string {
  const params = new URLSearchParams();
  params.set('tab', 'onto');
  params.set('kind', pick.kind);
  if (pick.kind === 'type' || pick.kind === 'erp') params.set('id', pick.id);
  return params.toString();
}

/** 처음 고를 것 — ERP 칸이 있으면 주문, 없으면 제품 라인. */
export function defaultPick(summary: Summary | null | undefined): Pick {
  return summary && summary.erp ? { kind: 'erp', id: 'erp:order' } : { kind: 'type', id: 'product_line' };
}

/** 왼쪽 목록 값 — {total, groups: [{key, label, count, types: [{type, label, count}]}], erp: [..] | null, defs: [..]}. */
export function navModel(summary: Summary | null | undefined): NavModel {
  const s = summary || {};
  const groups = (s.groups || []).map(function (g) {
    return { key: g.key, label: text(g.label), count: (g.types || []).length,
             types: (g.types || []).map(function (t) { return { type: t.type, label: text(t.label), count: t.count }; }) };
  });
  const kinds = groups.reduce(function (n, g) { return n + g.count; }, 0);
  const erp = s.erp ? (s.erp.types || []).map(function (t) {
    return { type: t.type, label: text(t.label), sub: text(t.sub), icon: text(t.icon).replace(/^i-/, '') || 'cube' };
  }) : null;
  const cq = s.cq || { covered: 0, total: 0 };
  const defs = [{ kind: 'links', label: '연결 종류', icon: 'link', count: String((s.links || []).length) }];
  if (s.erp) defs.push({ kind: 'erp_actions', label: '업무 종류', icon: 'flash', count: String((s.erp.actions || []).length) });
  defs.push({ kind: 'actions', label: '동작 종류', icon: 'properties', count: String((s.actions || []).length) });
  defs.push({ kind: 'cq', label: '점검 질문', icon: 'lab-test', count: (Number(cq.answered) || 0) + ' / ' + cq.total });
  return { kinds: kinds, groups: groups, erp: erp, defs: defs };
}

/** 찾기 칸 — 줄 글에 찾을 말이 있나(빈 말이면 늘 참). */
export function matches(label: unknown, query: unknown): boolean {
  const q = text(query).trim().toLowerCase();
  return !q || text(label).toLowerCase().indexOf(q) >= 0;
}

/** 지식 종류 상세 머리 아래 줄 — '3개 · 표준 schema:Product · 층 공통 · 능력 질문 4개가 필요'. */
export function typeSub(data: Partial<TypeDetail> | null | undefined): string {
  const d = data || {};
  const parts = ['지식 ' + (d.count || 0) + '개'];
  if ((d.layers || []).length) parts.push('쓰는 곳 ' + d.layers!.join(', '));
  parts.push('이 종류가 필요한 점검 질문 ' + (d.cq || []).length + '개');
  return parts.join(' · ');
}

export function rangeText(prop: Partial<PropRow>): string {
  const parts = [];
  if (prop.low !== null && prop.low !== undefined) parts.push(prop.low + ' 이상');
  if (prop.high !== null && prop.high !== undefined) parts.push(prop.high + ' 이하');
  return [text(prop.unit), parts.join(' ')].filter(Boolean).join(', ');
}

export function requiredText(prop: Partial<PropRow>): string {
  return prop.required === 'always' ? '필수' : prop.required === 'active' ? '사용 중일 때 필수' : '';
}

export function cardinalityText(link: Partial<TypeLinkRow>): string {
  if (link.direction === 'in') return '';
  const max = link.max === null || link.max === undefined ? '여러 개' : link.max;
  return link.min + ' ~ ' + max;
}

/** 연결 끝 이름들 — {type} 은 표시 표의 이름, {group} 은 '<묶음> 전체'. */
export function endsText(display: Display | null | undefined, groupLabels: Names | null | undefined, ends: LinkEnd[] | null | undefined): string {
  const types = (display && display.types) || {};
  return (ends || []).map(function (end) {
    if (end.group) return text((groupLabels || {})[end.group] || end.group) + ' 전체';
    return text((types[end.type as string] || {}).label || end.type);
  }).join(', ') || '없음';
}

/** ERP 물건 상세 머리 아래 줄 — ['표 orders + JSONB 칸 structured_data', '새 표 없음', '가림 4칸', '능력 질문 9개가 씀']. */
export function erpMeta(detail: Partial<ErpDetail> | null | undefined): string[] {
  const d = detail || {};
  const src = d.source || {};
  const parts = ['저장 위치 ' + text(src.table) + ' 표' + (src.json ? '의 ' + src.json + ' 항목' : ''), '새로 만든 표 없음'];
  if (d.masked) parts.push('AI에게 가리는 항목 ' + d.masked + '개');
  parts.push('이 정보를 쓰는 점검 질문 ' + (d.cq || []).length + '개');
  return parts;
}

export function accessTone(access: string): string {
  return Object.prototype.hasOwnProperty.call(ACCESS_TONES, access) ? ACCESS_TONES[access]! : 'primary';
}

/** 할 일 수준 꼬리표 색 — 사람만 빨강 · 0 읽기만 옅은 회색 · 그 밖 파랑. */
export function levelTone(action: { mode?: string; level_label?: string } | null | undefined): string {
  if (!action || action.mode === 'human') return 'danger';
  return /^0\b/.test(text(action.level_label)) ? '' : 'primary';
}

export function whereIcon(where: string): string {
  return WHERE_ICONS[where] || 'info-sign';
}

/** 질문 상태 넷 → [화면 말, 색 갈래](넷 다 색이 다르고 무채색은 쓰지 않는다). */
export const STATES: Record<string, [string, string]> = { answered: ['정답', 'success'], untested: ['시험 전', 'warning'], short: ['지식 부족', 'danger'],
               human: ['담당자 판단', 'primary'] };

/** 질문 줄의 상태 — {key, text, tone}(모르는 값은 모자람). */
export function stateOf(row: Partial<CqRow> | null | undefined): { key: string; text: string; tone: string } {
  const key = row && STATES[row.state as string] ? row.state as string : 'short';
  return { key: key, text: STATES[key]![0], tone: STATES[key]![1] };
}

/** 상태 칸 아래 작은 글 한 줄 — '시험 2문제 중 1 맞음' · '시험 문제 없음' · 사람이 정함이면 'AI 는 넘기면 맞아요'. */
export function examLine(row: { human?: boolean; exam?: ExamMark | null } | null | undefined): string {
  if (row && row.human) return 'AI가 담당자에게 넘기면 정답';
  const exam = row && row.exam;
  return exam && exam.judged ? '시험 ' + exam.judged + '문제 중 ' + (Number(exam.right) || 0) + '문제 정답' : '시험 문제 없음';
}

/** 연결 칩 글 — '「필요」 연결 2줄' · '「필요」 연결 아직 없음'(이름을 꺾쇠로 묶어 '필요 없다'로 읽히지 않게). */
export function linkChip(link: Partial<LinkNeed> | null | undefined): string {
  const head = "'" + text(link && link.label) + "'(으)로 이어진 것 ";
  return link && link.have ? head + (Number(link.count) || 0) + '건' : head + '아직 없음';
}

/** 재료가 이어진 질문 수(사람이 정함 빼고). */
export function materialsLinked(cq: Partial<Cq> | null | undefined): number {
  return ((cq && cq.rows) || []).filter(function (row) { return !row.human && row.covered; }).length;
}

/** 상태별 수 한 줄 — '맞게 답함 n · 시험 안 봄 n · 모자람 n · 사람이 정함 n. 번호가 안 붙은 시험 문제 n개.' */
export function stateSummary(cq: Partial<Cq> | null | undefined): string {
  const c = cq || {};
  const parts = ['answered', 'untested', 'short', 'human'].map(function (key) { return STATES[key]![0] + ' ' + (Number(c[key as 'answered']) || 0); });
  return parts.join(', ') + '. 점검 질문 번호가 정해지지 않은 시험 문제는 ' + (Number((c.exam_info || {}).untagged) || 0) + '개입니다.';
}

/** 점수 — {text, answered, total, before, change, help}. 맨 위 숫자는 맞게 답함 수. before 는 ERP 재료를 세기 전 (가) 수(erp
 *  칸이 있을 때만 — 재료가 이어진 질문 수가 ERP 로 바뀐 것). */
export function score(cq: Partial<Cq> | null | undefined): Score {
  const c = cq || { covered: 0, total: 0 };
  const before = c.covered_before === undefined || c.covered_before === null ? null : Number(c.covered_before);
  const answered = Number(c.answered) || 0;
  return { text: answered + ' / ' + c.total, answered: answered, total: Number(c.total) || 0, before: before,
           change: before === null ? '' : 'ERP 연결 전 ' + before + '개, 연결 후 ' + c.covered + '개',
           help: 'AI가 답할 수 있어야 하는 질문 가운데 매주 보는 AI 시험에서 문제를 모두 맞힌 질문 수입니다. 지식이 갖춰진 질문 ' +
                 materialsLinked(c) + '개, 담당자 판단 ' + (Number(c.human) || 0) + '개' + linkedText(c) };
}

/** 점수 줄에 붙일 한 마디 — ' · 이어진 지식 38%'(살아 있는 지식 가운데 잇기가 있는 비율). 값이 없으면 빈 글. */
export function linkedText(cq: Partial<Cq> | null | undefined): string {
  const pct = cq ? cq.linked_pct : null;
  return pct === undefined || pct === null || isNaN(Number(pct)) ? '' : ', 다른 지식과 연결된 지식 ' + Number(pct) + '%';
}

/** 점검 줄 — '안 이어진 지식 3개 · 규칙 어긋남 2개'(summary.health). 값이 없으면 빈 글. more(관리자 — 누르면 '지식 연결 현황')이면
 *  '연결 안 된 지식 3개 · 규칙 어긋남 2개 · 자세히 보기'. */
export function healthText(summary: Summary | null | undefined, more?: boolean): string {
  const h = summary && summary.health;
  if (!h) return '';
  const rule = '규칙 어긋남 ' + (Number(h.violations_total) || 0) + '개';
  return more ? '연결 안 된 지식 ' + (Number(h.unlinked) || 0) + '개 · ' + rule + ' · 자세히 보기'
              : '안 이어진 지식 ' + (Number(h.unlinked) || 0) + '개 · ' + rule;
}

/** 아직 못 푸는 질문(상태 '모자람'만) — 앞 n 개 {id, question, missing: [{label, erp}], erpFix} + 모두 수. 모자란 것은 재료 ·
 *  연결('「필요」 연결'), 재료가 다 있으면 시험 한 줄('시험 3문제 중 1 맞음'). */
export function fails(cq: Partial<Cq> | null | undefined, n: number): { total: number; rows: Fail[] } {
  const rows = ((cq && cq.rows) || []).filter(function (row) { return stateOf(row).key === 'short'; });
  return { total: rows.length, rows: rows.slice(0, n).map(function (row) {
    let missing = (row.needs || []).filter(function (x) { return !x.have; })
      .map(function (x) { return { label: text(x.label), erp: !!x.erp }; })
      .concat((row.links || []).filter(function (x) { return !x.have; })
        .map(function (x) { return { label: "'" + text(x.label) + "'로 이어진 것", erp: false }; }));
    if (!missing.length) missing = [{ label: examLine(row), erp: false }];
    return { id: text(row.id), question: text(row.question), missing: missing,
             erpFix: missing.length > 0 && missing.every(function (x) { return x.erp; }) };
  }) };
}

/** 문장으로 채우기 길을 달 줄인가 — 못 푸는 질문 가운데 회사 지식으로 채울 수 있는 모자람(kinds = 서버 data-fill-kinds
 *  {types, links})이 하나라도 있으면. ERP 재료만이거나 가격 규칙처럼 문장으로 못 채우는 것만 모자라면 달지 않는다. */
export function fillable(row: Partial<CqRow> | null | undefined, kinds: FillKinds | null | undefined): boolean {
  const k = kinds || {};
  const types = k.types || [];
  const links = k.links || [];
  if (!row || row.covered) return false;
  return (row.needs || []).some(function (n) { return !n.have && !n.erp && types.indexOf(n.type) >= 0; }) ||
         (row.links || []).some(function (l) { return !l.have && links.indexOf(l.kind) >= 0; });
}

/** 채우기 주소 — '/brain?tab=inbox' + '&fill=<질문 번호>'. */
export function fillHref(base: unknown, id: unknown): string {
  return text(base) + (text(base).indexOf('?') >= 0 ? '&' : '?') + 'fill=' + encodeURIComponent(text(id));
}
