/** 물어보기 화면의 답을 글과 단추로 바꾸는 일. DOM 은 만지지 않는다. */

import type { Display, Names } from '../lib/types';
import type { Answer, AskState, Evidence, Gaps, SettingField } from './types';

const CERTAINTY: Names = { high: '높음', medium: '보통', low: '낮음' };

const FEEDBACKS = ['helpful', 'not_helpful', 'wrong'];

const FEEDBACK_LABELS: Names = { helpful: '도움 됨', not_helpful: '도움 안 됨', wrong: '틀린 답' };

function labels(display: Display | null | undefined, group: 'confidences' | 'layers'): Names {
  return (display && display[group]) || {};
}

export interface Chip {
  key: string;
  name: string;
  type: string;
  href: string | null;
  meta: string;
}

/** 근거 칩 하나 — {key, name, type, href|null, meta}. 카드를 열 수 없으면 링크 없음. */
function chip(item: Evidence, display: Display | null | undefined, base: string | null | undefined, links: boolean): Chip {
  const conf = labels(display, 'confidences')[item.confidence!] || item.confidence || '';
  const meta = [conf, item.checked_at ? '마지막 확인 ' + item.checked_at : ''].filter(Boolean).join(' · ');
  return { key: item.key, name: item.name, type: item.type,
           href: links ? String(base || '/brain/items/') + String(item.key).split('/').map(encodeURIComponent).join('/') : null,
           meta: meta };
}

/** 확신 줄 — '근거: 확정 · 답이 맞을 가능성: 높음'(모름이면 빈 글). */
export function confidenceLine(data: Partial<Answer> | null, display: Display | null | undefined): string {
  if (!data || data.unknown) return '';
  const parts: string[] = [];
  if (data.confidence) parts.push('근거: ' + (labels(display, 'confidences')[data.confidence] || data.confidence));
  if (data.certainty) parts.push('답이 맞을 가능성: ' + (CERTAINTY[data.certainty] || data.certainty));
  return parts.join(' · ');
}

export interface AnswerView {
  cls: string;
  badge: string;
  text: string;
  confidence: string;
  chips: Chip[];
  checks: string;
  feedback: { value: string; label: string | undefined }[];
  fixLink: string | null;
}

/** 답 → 화면 값 {cls, badge, text, confidence, chips, checks, feedback, fixLink}. */
export function answerView(data: Partial<Answer> | null, display: Display | null | undefined, base?: string | null): AnswerView {
  const d: Partial<Answer> = data || {};
  const links = !!d.card_links;
  const chips = (d.evidence || []).map(function (item) { return chip(item, display, base, links); });
  const checks = (d.checks || []).map(function (item) {
    return { key: item.key, name: item.name, why: item.why || '확인 필요' };
  });
  return {
    cls: d.unknown ? 'is-unknown' : 'is-answer',
    badge: d.unknown ? '모름' : '',
    text: String(d.answer || ''),
    confidence: confidenceLine(d, display),
    chips: chips,
    checks: checks.length ? '확인 중이라 답에 쓰지 않은 지식: ' + checks.map(function (c) {
      return c.name + '(' + c.why + ')';
    }).join(', ') : '',
    feedback: FEEDBACKS.map(function (f) { return { value: f, label: FEEDBACK_LABELS[f] }; }),
    fixLink: links && chips.length ? chips[0]!.href + '#brain-card-propose' : null
  };
}

/** 피드백 본문 — 틀림만 고칠 말을 싣는다(빈 글이면 싣지 않는다). 모르는 값은 null. */
export function feedbackBody(choice: string | null, note?: string | null): { feedback: string; note?: string } | null {
  if (FEEDBACKS.indexOf(choice!) < 0) return null;
  const body: { feedback: string; note?: string } = { feedback: choice! };
  const text = String(note || '').trim();
  if (choice === 'wrong' && text) body.note = text.slice(0, 500);
  return body;
}

/** 피드백 주소 — '/…/questions/0/feedback' 의 0 을 질문 번호로. */
export function feedbackUrl(template: string | null, id: string | number | null): string {
  return String(template || '').replace(/\/0\/feedback$/, '/' + encodeURIComponent(String(id)) + '/feedback');
}

/** 오늘 남은 질문 글. */
export function leftText(n: unknown): string {
  const left = Number(n);
  return isFinite(left) ? '오늘 남은 질문 ' + Math.max(0, left) + '번' : '';
}

/** 상태 줄 — 꺼짐 · 단계 · 돈 상한 준비. */
export function stateText(state: AskState | null): string {
  const s: AskState = state || {};
  if (!s.enabled) return s.is_admin ? '물어보기가 꺼져 있습니다. 아래 설정에서 켤 수 있습니다.' : '물어보기가 꺼져 있습니다.';
  if (s.is_admin && s.cap_ready === false) return '하루 비용 한도가 비어 있어 답하지 않습니다. 아래 설정에서 정해 주세요.';
  return s.can_ask ? '' : '지금 공개 단계에서는 질문할 수 없습니다.';
}

/** 설정 칸 값 꼴 맞추기 — 칸 종류(bool · int · money · choice)대로. 틀리면 undefined. */
export function coerce(field: SettingField, raw: unknown): unknown {
  if (field.kind === 'bool') return !!raw;
  if (field.kind === 'int') {
    const n = Number(raw);
    return String(raw).trim() !== '' && Math.floor(n) === n ? n : undefined;
  }
  if (field.kind === 'money') return String(raw || '').trim() === '' ? null : String(raw).trim();
  const hit = (field.choices || []).filter(function (c) { return String(c.value) === String(raw); })[0];
  return hit ? hit.value : undefined;
}

/** 설정 바뀐 칸만 {이름: 값}(틀린 칸은 bad 목록). */
export function settingsChanges(fields: SettingField[] | null | undefined, raw: Record<string, unknown> | null | undefined): { changes: Record<string, unknown>; bad: string[] } {
  const changes: Record<string, unknown> = {};
  const bad: string[] = [];
  (fields || []).forEach(function (field) {
    if (!Object.prototype.hasOwnProperty.call(raw || {}, field.name)) return;
    const value = coerce(field, raw![field.name]);
    if (value === undefined) { bad.push(field.name); return; }
    const before = field.kind === 'money' && field.value !== null ? String(field.value) : field.value;
    if (value !== before) changes[field.name] = value;
  });
  return { changes: changes, bad: bad };
}

/** 빈 지식 줄 — [{layer, text}](층 이름 · 묶음 이름 · 수 · 틀림 수 · 마지막 날). */
export function gapRows(gaps: Gaps | null | undefined, display: Display | null | undefined): { layer: string; text: string }[] {
  const out: { layer: string; text: string }[] = [];
  const layers = (gaps && gaps.layers) || {};
  Object.keys(layers).forEach(function (layer) {
    (layers[layer] || []).forEach(function (g) {
      out.push({ layer: layer, text: (labels(display, 'layers')[layer] || layer) + ' · ' + g.label + ': ' + g.count + '건' +
                 (g.wrong ? '(틀린 답 ' + g.wrong + '건)' : '') + ', 마지막 ' + g.last });
    });
  });
  return out;
}
