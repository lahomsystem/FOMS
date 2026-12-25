/** 승인 대기 — 화면에 보일 셈 · 글(DOM 을 건드리지 않는다). */

import type { Card, Change, Display, LinkView } from '../lib/types';
import type { InboxCard, InboxChange } from './types';

export { DIFF_MAX, outsideDraft, textDiff } from './diff';

export interface Bin {
  key: string;
  title: string;
  short: string;
  line: string;
  secs: number;
}

export interface BinRow {
  key: string;
  title: string;
  n: number;
  line: string;
  mins: number;
  peek: string;
}

/** shell/review-view 가운데 여기서 쓰는 것. */
interface Review {
  actionsFor(view: Change, phone: boolean): { apply: unknown };
  bulkIds(cards: Card[]): number[];
}

type Deferred = Record<string, unknown> | null | undefined;

/** 화면 차례 · 글. secs = 한 장에 드는 어림 초(어림 분에만 쓴다). */
export const BINS: Bin[] = [
  { key: 'names', title: '① 다른 이름 등록', short: '① 다른 이름 등록',
    line: '영어 이름을 한글 이름으로 바꾸고, 같은 것을 부르는 다른 이름을 등록합니다. 안내 내용과 금액은 바뀌지 않습니다.', secs: 10 },
  { key: 'content', title: '② 새 지식과 수정된 지식', short: '② 새 지식과 수정된 지식',
    line: '새로 등록되거나 수정되는 지식입니다. 내용이 맞는지 확인해 주세요.', secs: 25 },
  { key: 'decide', title: '③ 사장님 결정이 필요한 항목', short: '③ 사장님 결정이 필요한 항목',
    line: '두 곳에 서로 다르게 적힌 내용입니다. 맞는 쪽을 골라 주세요.', secs: 40 },
  { key: 'mark', title: '④ 같은 내용이 적힌 곳 연결', short: '④ 같은 내용이 적힌 곳',
    line: '지식과 같은 내용이 적힌 다른 곳(채널톡 매크로, 스토어 상세 페이지 등)을 연결합니다. 안내 내용과 금액은 바뀌지 않습니다.', secs: 5 },
  { key: 'calc', title: '⑤ 견적 계산기 제품과 옵션', short: '⑤ 견적 계산기 제품과 옵션',
    line: '견적 계산기의 제품과 옵션을 지식으로 등록합니다. 금액은 견적 계산기의 금액을 그대로 씁니다.', secs: 5 },
  { key: 'rules', title: '⑥ 지식 연결', short: '⑥ 지식 연결',
    line: '정책과 가격 규칙이 어느 제품과 옵션, 어느 공정 단계에 해당하는지 연결합니다. 안내 내용과 금액은 바뀌지 않습니다.', secs: 25 }
];
export const KEYS = BINS.map(function (bin) { return bin.key; });
/** 서버가 잰 한 장 어림 초(30일 잰 값이 쌓인 묶음만 — GET /api/brain/inbox 의 est_secs). 없으면 위 고정 초. */
let est: Record<string, unknown> = {};

export function setEst(value: Record<string, unknown> | null | undefined): void {
  est = value && typeof value === 'object' ? value : {};
}

export function secsOf(bin: Bin): number {
  const got = Number(est[bin.key]);
  return got > 0 ? got : bin.secs;
}

/** '나중에 볼 것' 보기 — 묶음이 아니라 이 화면에서 접어 둔 카드(서버 쓰기 없음). */
export const LATER = 'later';
/** AI 할 일 제안 한 장 어림 초(할 일 쪽은 수만 알려 준다 — setCount('actions', n)). */
export const ACTION_SECS = 20;
/** ⑤ 줄 차례 — 브랜드(라홈 → 하우드 → 공통) → 이름. */
const BRAND_ORDER = ['LAHOM', 'HAUD', 'COMMON'];  // noqa: FOMS1 — 저장된 브랜드 값과 견준다

export function find(key: string): Bin | null {
  for (let i = 0; i < BINS.length; i += 1) if (BINS[i]!.key === key) return BINS[i]!;
  return null;
}

/** 카드의 묶음 — 모르는 값은 ②(한 장씩 보는 쪽)로. */
export function binOf(card: InboxCard | null | undefined): string {
  return KEYS.indexOf(String(card && card.bin)) >= 0 ? String(card!.bin) : 'content';
}

/** 어림 분 — 0장이면 0, 아니면 1분 이상. */
export function minutes(n: unknown, secs: number): number {
  const count = Math.max(0, Number(n) || 0);
  return count ? Math.max(1, Math.round((count * secs) / 60)) : 0;
}

export function counts(cards: InboxCard[] | null | undefined): Record<string, number> {
  const out: Record<string, number> = {};
  KEYS.forEach(function (key) { out[key] = 0; });
  (cards || []).forEach(function (card) { out[binOf(card)]! += 1; });
  return out;
}

function linkText(card: InboxCard, end: 'from' | 'to'): string {
  const link: Partial<LinkView> = (card.main && card.main.link) || {};
  return String(link[`${end}_label`] || link[end] || '');
}

function brandRank(card: InboxCard): number {
  const i = BRAND_ORDER.indexOf(String(card.brand));
  return i < 0 ? BRAND_ORDER.length : i;
}

/** 묶음 안 카드(⑤ 브랜드 → 이름, 나머지는 서버 차례 그대로 — ⑥ 은 서버의 쓰임 × 위험 차례). */
export function inBin(cards: InboxCard[] | null | undefined, key: string): InboxCard[] {
  const out = (cards || []).filter(function (card) { return binOf(card) === key; });
  if (key !== 'calc') return out;
  return out.slice().sort(function (a, b) {
    return (brandRank(a) - brandRank(b)) || String(a.title || a.name).localeCompare(String(b.title || b.name), 'ko');
  });
}

export function typeLabel(display: Display | null | undefined, type: string): string {
  const t = display && display.types && display.types[type];
  return t ? t.label : String(type || '');
}

/** 연결 제안 — '시작의 연결 이름(display.links out): 끝'. */
function linkPeek(card: InboxCard, display: Display | null | undefined, link: LinkView): string {
  const out = ((display && display.links) || {})[link.kind];
  return linkText(card, 'from') + '의 ' + ((out && (out.out || out.label)) || '연결 대상') + ': ' + linkText(card, 'to');
}

/** 첫 장 미리 보기 — 연결은 linkPeek, 그 밖은 '유형: 제목'(새로 만들면 '(새 지식)'). */
export function peekText(card: InboxCard | null | undefined, display: Display | null | undefined): string {
  if (!card) return '';
  if (card.group) return card.group.question;  // 묶음 자리표 카드
  const main: Partial<InboxChange> = card.main || {};
  if (main.link) return linkPeek(card, display, main.link);
  return typeLabel(display, card.type) + ': ' + (card.title || card.name || '') + (main.op === 'create' ? ' (새 지식)' : '');
}

/** 묶음 줄 — 카드가 있는 묶음만, 화면 차례로 [{key, title, n, line, mins, peek}]. */
export function binRows(cards: InboxCard[] | null | undefined, display: Display | null | undefined): BinRow[] {
  const n = counts(cards);
  return BINS.filter(function (bin) { return n[bin.key]! > 0; }).map(function (bin) {
    return { key: bin.key, title: bin.title, n: n[bin.key]!, line: bin.line, mins: minutes(n[bin.key], secsOf(bin)),
             peek: peekText(inBin(cards, bin.key)[0], display) };
  });
}

/** 빈 묶음 한 줄 — 카드가 하나도 없거나 빈 묶음이 없으면 빈 글. */
export function emptyLine(cards: InboxCard[] | null | undefined): string {
  const n = counts(cards);
  if (!(cards || []).length) return '';
  const empty = BINS.filter(function (bin) { return !n[bin.key]; }).map(function (bin) { return bin.title; });
  return empty.length ? empty.join(', ') + '에는 지금 처리할 항목이 없습니다.' : '';
}

/** 숫자 띠 — 어림은 묶음 줄 어림의 합 + AI 할 일 제안 어림(사람이 줄을 더해 보는 값과 같게). */
export function stripTotals(cards: InboxCard[] | null | undefined,
                            actions: unknown): { today: number; minutes: number; knowledge: number; actions: number } {
  const knowledge = (cards || []).length;
  const act = Math.max(0, Math.floor(Number(actions) || 0));
  const mins = binRows(cards, null).reduce(function (sum, row) { return sum + row.mins; }, 0) + minutes(act, ACTION_SECS);
  return { today: knowledge + act, minutes: mins, knowledge: knowledge, actions: act };
}

/** 주소의 묶음(?bin=names|…|rules|later) — 아니면 빈 글(목록으로). */
export function fromQuery(search: string | null | undefined): string {
  const match = /[?&]bin=([a-z]+)(?:&|$)/.exec(String(search || ''));
  return match && (KEYS.indexOf(match[1]!) >= 0 || match[1] === LATER) ? match[1]! : '';
}

/** 연 묶음을 적은 주소 — 닫으면 bin 이 빠진다. */
export function addressFor(page: string | null | undefined, bin: string | null | undefined,
                           search: string | null | undefined): string {
  // 문장으로 채우기 안내(?fill=E02)는 주소를 다시 쓸 때도 남긴다 — 새로 고쳐도 안내가 그대로 보이게(번호 꼴만).
  const fill = /[?&]fill=([A-Za-z]\d{1,3})(?:&|$)/.exec(String(search || ''));
  return String(page || '') + '?tab=inbox' + (bin ? '&bin=' + bin : '') + (fill ? '&fill=' + fill[1] : '');
}

/** 폰 나누기 — 폰에서 승인할 수 있는 카드(③ 질문은 폰에서도 정한다)와 'PC 에서 볼 것'(접어 둔 카드 포함 ). */
export function phoneSplit(cards: InboxCard[] | null | undefined, deferred: Deferred,
                           review: Review): { phone: InboxCard[]; pc: InboxCard[] } {
  const out: { phone: InboxCard[]; pc: InboxCard[] } = { phone: [], pc: [] };
  (cards || []).forEach(function (card) {
    const ok = binOf(card) === 'decide' || review.actionsFor(card.main, true).apply;
    (ok && !(deferred || {})[card.id] ? out.phone : out.pc).push(card);
  });
  return out;
}

/** 'PC 에서 볼 것' 요약 — 유형 이름(연결은 '연결')마다 수, 처음 나온 차례로. */
export function pcSummary(cards: InboxCard[] | null | undefined, display: Display | null | undefined): string {
  const order: string[] = [];
  const n: Record<string, number> = {};
  (cards || []).forEach(function (card) {
    const label = card.main && card.main.link ? '연결' : typeLabel(display, card.type);
    if (!n[label]) { n[label] = 0; order.push(label); }
    n[label] += 1;
  });
  return order.map(function (label) { return label + ' ' + n[label] + '건'; }).join(', ');
}

/** 때 글 — 오늘이면 'HH:MM', 아니면 'MM-DD'(created_at 은 'YYYY-MM-DD HH:MM'). */
export function whenText(createdAt: string | null | undefined, today: string): string {
  const match = /^(\d{4}-(\d{2}-\d{2})) (\d{2}:\d{2})/.exec(String(createdAt || ''));
  if (!match) return '';
  return match[1] === today ? match[3]! : match[2]!;
}

/** 등급 A 한꺼번에 대상 — 연 묶음이면 그 묶음(표 묶음 · ③ · ⑥ · 나중에 보기는 없음), 목록이면 표 묶음 · ③ · ⑥ 을 뺀 카드
 *  (⑥ 은 한 장씩). */
export function bulkScope(cards: InboxCard[] | null | undefined, bin: string, wide: string[] | null | undefined,
                          deferred: Deferred, review: Review): number[] {
  const tables = (wide || []).concat(['decide', 'rules']);
  if (bin && (tables.indexOf(bin) >= 0 || bin === LATER)) return [];
  const pool = bin ? inBin(cards, bin) : (cards || []).filter(function (card) { return tables.indexOf(binOf(card)) < 0; });
  return review.bulkIds(pool.filter(function (card) { return !(deferred || {})[card.id]; }));
}

/** '체크한 줄 승인' 확인 창 글 — 한 번 누름에 여러 줄이 바로 바뀐다. */
export function confirmTableText(n: number): string {
  return '체크한 ' + n + '건을 승인할까요? 승인하면 바로 반영되고, 이전 내용은 변경 이력에 남습니다.';
}

/** 한꺼번에 승인 결과 글. */
export function doneText(done: number, failed: number): string {
  return done + '건을 승인했습니다.' + (failed ? ' ' + failed + '건은 승인하지 못했습니다. 카드에서 한 건씩 확인해 주세요.' : '');
}
