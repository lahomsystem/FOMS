/** 날짜와 상태를 화면에 적는 말. 며칠째인지는 서버가 세어 주고, 여기서는 말로만 바꾼다. */
import { parseDay, shiftIso, weekdayOf } from '../../shell/dates';
import type { Confirm, HoldCheck, PayInquiry, ScheduleKind, Waiting } from './types';

const DAY_MS = 86_400_000;

const KIND_WORDS: Record<ScheduleKind, string> = { construction: '시공', measurement: '실측', as: 'AS' };

export function kindWord(kind: ScheduleKind): string {
  return KIND_WORDS[kind];
}

/** "12/28(월)". */
export function dayText(iso: string): string {
  const day = parseDay(iso);
  return day ? `${day.getMonth() + 1}/${day.getDate()}(${weekdayOf(day)})` : iso;
}

/** "오늘" · "D-4" · "3일 지남". */
export function dayLeft(iso: string, today: string): string {
  const [day, from] = [parseDay(iso), parseDay(today)];
  if (!day || !from) return '';
  const left = Math.round((day.getTime() - from.getTime()) / DAY_MS);
  if (left === 0) return '오늘';
  return left > 0 ? `D-${left}` : `${-left}일 지남`;
}

/** "12/28(월) · D-4". */
export function dayAndLeft(iso: string, today: string): string {
  return `${dayText(iso)} · ${dayLeft(iso, today)}`;
}

/** 도면이 온 때: ["오늘", "14:20"] · ["어제", "17:05"] · ["12/18", "09:30"]. */
export function cameText(at: string, today: string): [string, string] {
  const iso = at.slice(0, 10);
  const time = at.slice(11, 16);
  if (iso === today) return ['오늘', time];
  if (iso === shiftIso(today, -1)) return ['어제', time];
  const day = parseDay(iso);
  return [day ? `${day.getMonth() + 1}/${day.getDate()}` : '', time];
}

/** 고객에게 갔거나 갔을 수 있는가. 이때 보내기 단추는 [다시 보내기]다. */
export function isSentOnce({ state }: Confirm): boolean {
  return state === 'sent' || state === 'link' || state === 'unsure';
}

/** 휴대폰 줄 왼쪽: "6일" · "오늘" · "방금" · "안 보냄" · "확인 필요". */
export function confirmLeft({ state, days, just_now }: Confirm): string {
  if (state === 'unsure') return '확인 필요';
  if (state !== 'sent' && state !== 'link') return '안 보냄';
  if (just_now) return '방금';
  return days ? `${days}일` : '오늘';
}

/** 아직 안 보낸 도면이 온 지 며칠인가: "오늘 온 도면" · "도면 온 지 3일". 온 날을 모르면 빈 글자. */
function cameDays(days: number | null): string {
  if (days === null) return '';
  return days ? `도면 온 지 ${days}일` : '오늘 온 도면';
}

/** 휴대폰 줄 둘째 줄. */
export function confirmSub({ state, days, sub }: Confirm): string {
  const came = state === 'unsent' ? cameDays(days) : '';
  return came ? `${came} · ${sub}` : sub;
}

/** 언제 무엇으로 보냈는지, 왜 못 보냈는지. 줄에 이미 적은 말뿐이면 빈 글자. */
export function sentHow({ state, sub }: Confirm): string {
  return state === 'sent' || state === 'link' || state === 'failed' ? sub : '';
}

/** PC 줄 오른쪽 딱지: "보낸 지 6일" · "링크 만든 지 2일" · "도면 온 지 3일" · "확인 필요". */
export function confirmBadge({ state, days, just_now }: Confirm): string {
  if (state === 'unsure') return '확인 필요';
  if (state !== 'sent' && state !== 'link') return cameDays(days) || '안 보냄';
  const done = state === 'sent' ? '보냄' : '만듦';
  if (just_now) return `방금 ${done}`;
  if (!days) return `오늘 ${done}`;
  return state === 'sent' ? `보낸 지 ${days}일` : `링크 만든 지 ${days}일`;
}

/** 무엇을 물었는가: "시공 12/9(수) · 가상손님 · 붙박이장". 달 전체를 물었으면 "12월 전체". */
export function payAbout({ month, day, customer, item }: PayInquiry): string {
  return [day ? `시공 ${dayText(day)}` : `${Number(month.slice(5, 7))}월 전체`, customer, item].filter(Boolean).join(' · ');
}

/** 왜 보류했고 무엇만 멈췄는가: "자재가 안 들어옴 · 신발장만 멈춤". */
export function holdWhy({ reason, only }: HoldCheck): string {
  return [reason || '까닭 없음', only.length ? `${only.join(', ')}만 멈춤` : ''].filter(Boolean).join(' · ');
}

/** 도면팀이 그리는 도면을 언제 쓰는가: "시공 12/31(목)" · "AS 방문일 미정". */
export function waitingDue({ kind, due }: Waiting): string {
  if (kind === 'as') return due ? `AS ${dayText(due)}` : 'AS 방문일 미정';
  return due ? `시공 ${dayText(due)}` : '시공일 미정';
}

/** 도면팀이 며칠째 그리고 있는가: "방금 요청" · "오늘 요청" · "4일째". 모르면 빈 글자. */
export function waitingText({ days, just_now }: Waiting): string {
  if (just_now) return '방금 요청';
  if (days === null) return '';
  return days ? `${days}일째` : '오늘 요청';
}

/** '2차 도면'. 몇 차인지 모르면 '도면'. */
export function drawingName(round: string): string {
  return round ? `${round} 도면` : '도면';
}

/** 'AS 도면 1차'. 몇 차인지 모르면 'AS 도면'. */
export function asDrawingName(round: string): string {
  return round ? `AS 도면 ${round}` : 'AS 도면';
}
