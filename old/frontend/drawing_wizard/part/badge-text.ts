/**
 * 그림 종류를 사람에게 알리는 글. 딱지 · 미니 막대 · 여러 장 바꾸기 알림이 쓴다.
 */
import type { Part, PartLabel, SheetObject } from '../core/types';
import { UNSURE } from './ai';
import { isMem } from './memory';
import { pairChanged } from './pair';

/** ai 는 점선, user 는 초록, unsure 는 주황. wait 는 알아보는 중이라 딱지가 없다. */
export type BadgeKind = 'ai' | 'user' | 'unsure' | 'wait';

/** 딱지에 적는 글. text 는 pre + label 이고, 좁은 자리에서는 label 만 보인다. */
export interface BadgeInfo { kind: BadgeKind; text: string; pre: string; label: string; pair?: boolean }

/** 미니 막대의 종류 칸 옆에 보이는 것. note 는 짧은 글, title 은 풍선 말, ok 는 [맞음] 단추를 보이는지. */
export interface PartHint { kind: 'none' | 'unsure' | 'user' | 'ai'; note: string; ok: boolean; title: string }

/** 여러 장을 한꺼번에 바꿀 때의 장수 · 바꿀 그림 · 알림 글. */
export interface LabelPlan { count: number; change: string[]; text: string }

function pct(conf: number | undefined): string { return (typeof conf === 'number' && isFinite(conf)) ? Math.round(conf * 100) + '%' : ''; }

/** 딱지 글과 모양. */
export function badgeInfo(part: Part | null | undefined, th: number, isWaiting: boolean): BadgeInfo {
  const unsure: BadgeInfo = { kind: 'unsure', text: '? ' + UNSURE, pre: '', label: '? ' + UNSURE };
  if (!part || !part.label) { return isWaiting ? { kind: 'wait', text: '', pre: '', label: '' } : unsure; }
  if (part.label === UNSURE) { return unsure; }
  let out: Pick<BadgeInfo, 'kind' | 'pre' | 'pair'> = { kind: 'ai', pre: '' };
  if (part.src === 'user') { out = { kind: 'user', pre: '✓ ' }; }
  else if (pairChanged(part, th)) { out = { kind: 'ai', pre: 'AI 짝 규칙 · ', pair: true }; }
  else { out.pre = 'AI ' + (pct(part.conf) ? pct(part.conf) + ' · ' : '· '); }
  return { ...out, label: part.label, text: out.pre + part.label };
}

/** AI 가 붙인 이름에 다는 글. */
function guessHint(part: Part, th: number): PartHint {
  const p = pct(part.conf);
  const memo = '사람이 고른 비슷한 그림을 따랐어요 — 틀리면 숫자키 1~9, 맞으면 Enter';
  if (isMem(part)) { return { kind: 'ai', note: 'AI 기억', ok: true, title: memo }; }
  const pair = pairChanged(part, th);
  let title = 'AI 짐작' + (pair && part.ai ? ' ' + part.ai : '') + (p ? '(확신 ' + p + ')' : '') +
    ' — 틀리면 숫자키 1~9, 맞으면 Enter';
  if (pair) { title += ' · 주방 짝 규칙: 빗금 많은 쪽 = 내부'; }
  return { kind: 'ai', note: pair ? 'AI 짝 규칙' : ('AI ' + p).trim(), ok: true, title: title };
}

/** 미니 막대의 종류 칸 옆에 보일 글. */
export function partHint(part: Part | null | undefined, th: number): PartHint {
  if (!part || !part.label) {
    return { kind: 'none', note: '', ok: false, title: '그림 종류 — 숫자키 1~9로 고르고 0은 미분류' };
  }
  const p = pct(part.conf);
  if (part.label === UNSURE) {
    const why = (part.src === 'ai' && p) ? 'AI가 잘 모르는 그림(확신 ' + p + ')' : '미분류';
    return { kind: 'unsure', note: '골라 주세요', ok: false, title: why + ' — 숫자키 1~9로 골라 주세요' };
  }
  if (part.src === 'user') {
    return { kind: 'user', note: '확인', ok: false, title: '사람이 확인한 종류 — 다음 AI 학습에 씁니다 · 바꾸려면 숫자키 1~9' };
  }
  return guessHint(part, th);
}

/** 받침에 맞춘 '로/으로' (ㄹ 받침은 '로'). */
export function withRo(word: string): string {
  const s = String(word || ''), c = s.charCodeAt(s.length - 1) - 0xAC00;
  if (!(c >= 0 && c <= 11171)) { return s + '(으)로'; }
  const fin = c % 28;
  return s + (fin === 0 || fin === 8 ? '로' : '으로');
}

/** 여러 장 숫자키 — 고른 객체 중 그림만, 이미 사람이 같은 이름으로 정한 그림은 빼고 바꾼다. */
export function multiLabelPlan(objs: SheetObject[], label: PartLabel): LabelPlan {
  const imgs = objs.filter(function (x) { return x && x.type === 'image'; });
  const change = imgs.filter(function (x) {
    return !(x.type === 'image' && x.part && x.part.src === 'user' && x.part.label === label);
  }).map(function (x) { return x.id; });
  return { count: imgs.length, change: change,
    text: imgs.length ? '고른 그림 ' + imgs.length + '장을 ' + withRo(label) + ' 정했어요' : '' };
}
