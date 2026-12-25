/** 제안(지식을 바꾸자는 말)을 화면에 보일 글과 서버에 보낼 값으로 바꾼다. */

import type {
  ActionSpec, Backing, Card, Change, Choice, Display, FieldChange, FieldValue, Gate, LinkView, Names, Similar, Touches,
} from '../lib/types';

export type Edits = Record<string, FieldValue>;

export interface DiffRow {
  field: string;
  label: string;
  before: string;
  after: string;
  proposed: string | null;
}

/** 카드에 놓을 단추. `hint` 는 휴대폰의 'PC에서 볼 것' 안내. */
export interface Buttons {
  apply: boolean;
  edit: boolean;
  reject: boolean;
  later: boolean;
  hint: boolean;
}

interface ApplyOptions {
  viewMs?: number;
  edits?: Edits | null;
  confirmed?: boolean;
}

interface ApplyBody {
  base_version: number | null;
  view_ms?: number;
  edits?: Edits;
  confirm?: { field: string; value: string };
}

const EDITABLE = ['name', 'text', 'valid_from', 'valid_to'];
const DATE_FIELDS = ['valid_from', 'valid_to', 'checked_at'];

function labels<K extends keyof Display>(display: Display | null, group: K): NonNullable<Display[K]> | Record<string, never> {
  return (display && display[group]) || {};
}

const GROUP_OF_FIELD: Record<string, 'statuses' | 'confidences' | 'grades' | 'visibilities'> = {
  status: 'statuses', confidence: 'confidences', risk_grade: 'grades', visibility: 'visibilities',
};

/** 코드 한 토막의 이름. 고르기 값이 아니면 그대로 글로 바꾼다. */
function choiceName(choices: Names | null, value: unknown): string {
  const code = String(value);
  return choices && Object.prototype.hasOwnProperty.call(choices, code) ? choices[code] as string : code;
}

/** 글이나 수 하나. 확인 칸의 글은 목록이 ' · ' 로 이어져 오므로 마디마다 바꾼다. */
function plainValue(field: string, value: string | number | boolean, display: Display, unit?: string | null): string {
  if (typeof value === 'number' && unit) return String(value) + unit;
  const group = GROUP_OF_FIELD[field];
  if (group) return labels(display, group)[String(value)] || String(value);
  const choices = labels(display, 'choices')[field] || null;
  return choices ? String(value).split(' · ').map((part) => choiceName(choices, part)).join(' · ') : String(value);
}

/** 칸 값을 보이는 글로 바꾼다. 고르기 값은 이름으로 바꾼다. */
export function valueText(field: string, value: FieldValue, display: Display, unit?: string | null): string {
  if (value === null || value === undefined || value === '') return '(없음)';
  if (Array.isArray(value)) {
    const choices = labels(display, 'choices')[field] || null;
    return value.length ? value.map((one) => choiceName(choices, one)).join(' · ') : '(빈 목록)';
  }
  if (typeof value === 'object') return '세부 항목 ' + Object.keys(value).length + '개';
  return plainValue(field, value, display, unit);
}

/** 바뀌는 칸마다 앞뒤 글. `proposed` 는 고쳐서 승인하기 전에 처음 제안한 값이고 없으면 null. */
export function diffRows(fields: FieldChange[] | null | undefined, display: Display): DiffRow[] {
  return (fields || []).map(function (row) {
    const unit = row.unit || null;
    return { field: row.field, label: row.label || labels(display, 'fields')[row.field] || row.field,
             before: valueText(row.field, row.before, display, unit), after: valueText(row.field, row.after, display, unit),
             proposed: Object.prototype.hasOwnProperty.call(row, 'proposed')
               ? valueText(row.field, row.proposed, display, unit) : null };
  });
}

/** 연결 이름은 시작 쪽에서 부르는 이름이다. */
function linkSummary(link: LinkView, display: Display): string {
  const names = labels(display, 'links')[link.kind];
  return (link.from_label || link.from) + '의 ' + (names?.out || names?.label || link.kind) + ': ' + (link.to_label || link.to);
}

/** 카드 한 줄 요약. '고침 · 유형 · 이름 (바뀌는 항목: 칸들)' 또는 '연결 더함 · 시작의 적용 대상: 끝'. */
export function summary(card: Card, display: Display): string {
  const view = card.main;
  const op = (labels(display, 'ops')[view.op] || view.op) + ' · ';
  if (view.link) return op + linkSummary(view.link, display);
  const type = labels(display, 'types')[card.type]?.label || card.type;
  const names = diffRows(view.fields, display).map((row) => row.label);
  const tail = view.op === 'update' && names.length ? ' (바뀌는 항목: ' + names.join(', ') + ')' : '';
  return op + type + ' · ' + (card.title || card.name) + tail;
}

/** 자동 검사 줄(통과 · 안 됨 · 아직). */
export function gateRows(gates: Gate[] | null | undefined, display: Display): { label: string; text: string; cls: string }[] {
  return (gates || []).map(function (gate) {
    const cls = gate.value === 'pass' ? 'is-pass' : (gate.value === 'fail' ? 'is-fail' : 'is-wait');
    return { label: labels(display, 'gates')[gate.name] || gate.name,
             text: labels(display, 'gate_values')[gate.value] || gate.value, cls: cls };
  });
}

/** 카드에 놓을 단추. 휴대폰은 승인과 '나중에'만 있고, 그사이 지식이 바뀌었으면 승인이 없다. */
export function actionsFor(view: Change, phone: boolean): Buttons {
  const stale = !!(view.base && view.base.changed);
  if (phone) {
    return { apply: !!view.phone_ok && !stale, edit: false, reject: false, later: true, hint: !view.phone_ok };
  }
  const editable = (view.op === 'create' || view.op === 'update') && editableFields(view).length > 0;
  return { apply: !stale, edit: editable && !stale, reject: true, later: true, hint: false };
}

function isEditable(row: FieldChange): boolean {
  return row.editable === undefined ? EDITABLE.indexOf(row.field) >= 0 : !!row.editable;
}

/** 고쳐서 승인할 때 고칠 수 있는 칸. 제안이 바꾸지 않은 내용 칸(`edit_extra`)도 든다. */
export function editRows(view: Change): FieldChange[] {
  return (view.fields || []).filter(isEditable).concat((view.edit_extra || []).filter(isEditable));
}

function editableFields(view: Change): string[] {
  return editRows(view).map(function (row) { return row.field; });
}

/** 입력란의 글을 칸의 자료형으로 바꿔, 제안한 값과 달라진 칸만 모은다. 빈 칸은 null. */
export function editsFrom(view: Change, values: Record<string, string>): Edits | null {
  const out: Edits = {};
  let count = 0;
  editRows(view).forEach(function (row) {
    if (!Object.prototype.hasOwnProperty.call(values || {}, row.field)) return;
    const datatype = row.datatype || (DATE_FIELDS.indexOf(row.field) >= 0 ? 'date' : 'text');
    const value = row.field === 'text' || row.field === 'name' ? values[row.field] : fieldValue(datatype, values[row.field]);
    if (JSON.stringify(value === undefined ? null : value) !== JSON.stringify(row.after === undefined ? null : row.after)) {
      out[row.field] = value;
      count += 1;
    }
  });
  return count ? out : null;
}

/** 중요한 값을 확인했다는 표시. 고쳐서 승인하면 고친 값을 확인한 것으로 보낸다. */
function confirmFor(field: string, value: string, edits?: Edits | null): { field: string; value: string } {
  const edited = edits && Object.prototype.hasOwnProperty.call(edits, field);
  return { field, value: edited ? String(edits[field] === null ? '' : edits[field]) : value };
}

/** 승인할 때 보내는 것. 결정하는 데 걸린 시간은 1ms 이상 쟀을 때만 싣는다. */
export function applyBody(view: Change, opts?: ApplyOptions): ApplyBody {
  const { viewMs, edits, confirmed } = opts || {};
  const body: ApplyBody = { base_version: view.base_version === undefined ? null : view.base_version };
  const ms = Math.round(Number(viewMs) || 0);
  if (ms >= 1) body.view_ms = ms;
  if (edits) body.edits = edits;
  if (view.confirm && confirmed) body.confirm = confirmFor(view.confirm.field, view.confirm.value, edits);
  return body;
}

/** 한꺼번에 승인할 수 있는 제안. 그사이 지식이 바뀐 것은 뺀다. */
export function bulkIds(cards: Card[] | null | undefined): number[] {
  return (cards || []).filter(function (card) {
    return card.main.bulk_ok && !(card.main.base && card.main.base.changed);
  }).map(function (card) { return card.main.id; });
}

/** 제안한 뒤 지식이 바뀌었다는 경고. 바뀌지 않았으면 빈 글. */
export function conflictText(view: Change): string {
  if (!view.base || !view.base.changed) return '';
  const was = view.base_version === null || view.base_version === undefined ? '없음' : '버전 ' + view.base_version;
  const now = view.base.current === null || view.base.current === undefined ? '없음' : '버전 ' + view.base.current;
  return '제안이 만들어진 뒤 이 지식이 수정되었습니다(제안 당시 ' + was + ', 현재 ' + now + '). 이 제안은 승인할 수 없습니다. 거절하거나 지식 화면에서 다시 제안해 주세요.';
}

/** 근거 사진의 주소. 사진이 아닌 근거는 null 이고 글로만 보인다. */
export function evidenceHref(ref: string | null | undefined): string | null {
  const match = /^photo:(\d+)\/(\d+)$/.exec(String(ref || ''));
  return match ? '/cs-agent/turns/' + match[1] + '/photos/' + match[2] : null;
}

export function similarText(similar: Similar | null | undefined): string {
  if (!similar || !similar.count) return '비슷한 사례 없음(이 제안을 뒷받침하는 사례가 아직 없습니다)';
  const span = similar.first === similar.last ? similar.first : similar.first + ' ~ ' + similar.last;
  return '비슷한 사례 ' + similar.count + '건 (' + span + ')';
}

/** 이 제안을 뒷받침하는 상담의 수와 날짜. 없으면 빈 글. */
export function backingText(backing: Backing | null | undefined): string {
  if (!backing || !backing.count) return '';
  const parts = ['받침 상담 ' + backing.count + '건'];
  if (backing.first) parts.push('처음 ' + backing.first);
  if (backing.last) parts.push('마지막 ' + backing.last);
  const text = parts.join(' · ');
  return backing.deleted ? text + ' (지워진 상담 ' + backing.deleted + '건 포함)' : text;
}

export function waitingText(waiting: number | null | undefined): string {
  return waiting ? '이 지식 근처에서 기다리는 말 ' + waiting + '개' : '';
}

/** 이 지식을 고치면 함께 봐야 할 것. */
export function touchText(touches: Touches | null | undefined, copies?: number): string {
  const parts: string[] = [];
  const { items, total } = touches || { items: [], total: 0 };
  if (items.length) {
    const names = items.map(function (t) { return t.name; }).join(', ');
    const more = total > items.length ? ' 외 ' + (total - items.length) + '개' : '';
    parts.push('연결된 지식 ' + total + '개: ' + names + more);
  }
  if (copies) parts.push('함께 수정해야 할 곳 ' + copies + '곳(채널톡 매크로, 스토어 상세 페이지 등)');
  return parts.length ? parts.join('. ') : '연결된 지식 없음';
}

/** AI 제안이 한 주에 몇 건 남았는지 적는 줄. */
export function aiLine(data: { ai?: { cap: number; left: number }; counts?: { ai_waiting?: number } } | null): string {
  const ai = (data && data.ai) || { cap: 20, left: 0 };
  const waiting = (data && data.counts && data.counts.ai_waiting) || 0;
  return 'AI 제안은 한 주에 ' + ai.cap + '건까지 받을 수 있고, 이번 주에 ' + ai.left + '건 남았습니다.' + (waiting ? ' 순서를 기다리는 AI 제안이 ' + waiting + '건 있습니다.' : '') +
    ' AI 제안은 4주가 지나면 자동으로 닫힙니다.';
}

export function recheckWhen(item: { days?: number | null }): string {
  const days = Number(item.days) || 0;
  if (days < 0) return '확인일이 ' + (-days) + '일 지남';
  if (days === 0) return '오늘이 확인일';
  return days + '일 뒤 확인';
}

/** 되돌려진 변경 묶음에 붙는 글. */
export function rollbackText(mark: { into: number; at: string } | null | undefined): string {
  return mark ? mark.into + '차 반영에서 되돌림(' + mark.at + ')' : '';
}

/** 입력란의 글을 칸의 자료형으로 바꾼다. 빈 칸은 null. */
export function fieldValue(datatype: string, raw: string | null | undefined): FieldValue {
  const text = String(raw === null || raw === undefined ? '' : raw).trim();
  if (!text) return null;
  if (datatype === 'int' || datatype === 'number') {
    const number = Number(text);
    return Number.isFinite(number) ? number : text;
  }
  if (datatype === 'list') {
    return text.split(',').map(function (x) { return x.trim(); }).filter(function (x) { return x; });
  }
  return text;
}

/** 지금 값과 달라진 칸만 모은다. 달라진 것이 없으면 null. */
export function changedAfter(current: Edits | null | undefined, values: Edits | null | undefined): Edits | null {
  const out: Edits = {};
  let count = 0;
  const given = values || {};
  Object.keys(given).forEach(function (name) {
    const was = current && Object.prototype.hasOwnProperty.call(current, name) ? current[name] : null;
    if (JSON.stringify(was === undefined ? null : was) === JSON.stringify(given[name])) return;
    out[name] = given[name];
    count += 1;
  });
  return count ? out : null;
}

export function actionLabel(actions: ActionSpec[] | null | undefined, name: string): string {
  const found = (actions || []).filter(function (a) { return a.name === name; })[0];
  return found ? found.label : name;
}

/** 동작의 칸 하나에서 고를 수 있는 값(거절하는 까닭 따위). */
export function actionChoices(actions: ActionSpec[] | null | undefined, name: string, param: string): Choice[] {
  const found = (actions || []).filter(function (a) { return a.name === name; })[0];
  const spec = found && found.params.filter(function (p) { return p.name === param; })[0];
  return (spec && spec.choices) || [];
}

/** 카드를 보인 뒤 누를 때까지 걸린 시간(밀리초). */
export function elapsed(start: number, now: number): number {
  return Math.max(0, Math.round(Number(now) - Number(start)));
}
