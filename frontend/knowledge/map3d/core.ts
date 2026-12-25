/**
 * 뇌 보기 순수 계산 — 키 해시 · 씨앗 난수 · 뇌 부위 · 점 색과 밝기 · 그래픽 판별. three 도 화면도 건드리지 않는다.
 *
 * 같은 키면 늘 같은 자리에 놓이도록 물리 배치 대신 해시와 씨앗 난수를 쓴다.
 */
import type { Display } from '../lib/types';
import type { AroundItem, CanShow, PointRow, PointsAnswer, ScreenEnv } from './types';

export type Rgb = [number, number, number];

/** FNV-1a 32비트 해시 — 같은 글이면 늘 같은 수. */
export function hashKey(text: unknown): number {
  let h = 0x811c9dc5;
  const s = String(text || '');
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** mulberry32 — 씨앗 하나로 0 이상 1 미만 수를 차례로 낸다. */
export function seededRandom(seed: number): () => number {
  let a = seed >>> 0;
  return function next(): number {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function randomForKey(key: unknown): () => number {
  return seededRandom(hashKey(key));
}

/** 뇌 부위 — 이름 · 층 · 까닭. 차례 = 범례 차례. */
export const REGIONS = [
  { code: 'base', name: '가운데 깊은 곳', layer: '공통 바탕(제품, 규격, 제작 조건, 용어)', why: '모든 팀이 기대는 바탕' },
  { code: 'frontal', name: '앞쪽(이마엽)', layer: '사장님 결정, 정책, 가격 규칙, AI 업무', why: '판단 · 규칙' },
  { code: 'temporal', name: '옆쪽(관자엽)', layer: '상담 지식', why: '말 · 언어' },
  { code: 'occipital', name: '뒤쪽(뒤통수엽)', layer: '도면 지식', why: '보기 · 그림' },
  { code: 'motor', name: '정수리 띠(운동 피질)', layer: '생산 지식(아직 없음)', why: '손 · 만들기' },
  { code: 'hippo', name: '안쪽 해마 자리', layer: '관찰 기록, 사례', why: '기억' }
];

const TYPE_REGION: Record<string, string> = {
  brand: 'base', product_line: 'base', option: 'base', spec: 'base', build_rule: 'base', term: 'base', fact: 'base',
  policy: 'frontal', price_rule: 'frontal', owner_decision: 'frontal', conflict: 'frontal', question: 'frontal',
  situation: 'temporal', template: 'temporal', lesson: 'temporal', tone: 'temporal', image_read_rule: 'temporal',
  part_kind: 'occipital', bom_rule: 'occipital', drawing_rule: 'occipital',
  case: 'hippo', image_read: 'hippo', photo_observation: 'hippo'
};
const LAYER_REGION: Record<string, string> = { common: 'base', cs: 'temporal', drawing: 'occipital', production: 'motor' };

/** 유형(먼저) · 층 → 부위 코드. 관찰 · 에이전트 일은 어느 층이든 유형대로. */
export function regionOf(type: string, layer?: string): string {
  return TYPE_REGION[type] || LAYER_REGION[layer!] || 'base';
}

export const FLAG_DRAFT = 1;
export const FLAG_RETIRED = 2;
export const FLAG_STALE = 4;
const STALE = '#fb923c'; // --brain-stale 계열(어두운 바탕용으로 밝힘)
const RETIRED = '#9ca3af'; // --brain-retired 색
const FALLBACK = '#94a3b8';

/** '#rrggbb' → [r, g, b](0..1). 틀리면 회청색. */
export function hexRgb(hex: unknown): Rgb {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || ''));
  const n = parseInt(m ? m[1]! : FALLBACK.slice(1), 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}

/** 흰색 쪽으로 섞기 — 화면 표의 진한 유형 색을 어두운 3D 바탕에서 보이게(같은 색 계열 유지). */
export function lighten(rgb: Rgb, amount: unknown): Rgb {
  const k = Math.max(0, Math.min(1, Number(amount) || 0));
  return [rgb[0] + (1 - rgb[0]) * k, rgb[1] + (1 - rgb[1]) * k, rgb[2] + (1 - rgb[2]) * k];
}

/** 상태 표시 비트(초안 · 은퇴 · 낡음) — 항목 줄(status · stale)에서. */
export function flagsOf(item?: AroundItem | null): number {
  let f = 0;
  if (item && item.status === 'draft') f |= FLAG_DRAFT;
  if (item && item.status === 'retired') f |= FLAG_RETIRED;
  if (item && item.stale) f |= FLAG_STALE;
  return f;
}

/** 점 색 — 은퇴 회색 > 낡음 주황 > 유형 색(밝힌 것). */
export function pointColor(type: string, flags: number, display?: Display): Rgb {
  if (flags & FLAG_RETIRED) return hexRgb(RETIRED);
  if (flags & FLAG_STALE) return hexRgb(STALE);
  const t = display && display.types && display.types[type];
  return lighten(hexRgb(t ? t.color : FALLBACK), 0.42);
}

/** 링크 종류 색(밝힌 것) — 고른 항목의 신경 줄 · 빛 흐름. */
export function linkColor(kind: string, display?: Display): Rgb {
  const l = display && display.links && display.links[kind];
  return lighten(hexRgb(l ? l.color : FALLBACK), 0.35);
}

/** 밝기 0..1 — 쓰인 횟수 log 눈금(가장 많이 쓰인 항목 = 1). 은퇴는 늘 흐리게. */
export function glow(usage: unknown, maxUsage: unknown, flags: number): number {
  if (flags & FLAG_RETIRED) return 0.1;
  const top = Math.max(1, Number(maxUsage) || 0);
  return Math.log1p(Math.max(0, Number(usage) || 0)) / Math.log1p(top);
}

/** /api/brain/points 답 → [{key, type, flags, usage}](모르는 유형 번호는 빈 유형). */
export function decodePoints(data?: PointsAnswer): PointRow[] {
  const types = (data && data.types) || [];
  return ((data && data.rows) || []).map(function (row: Array<string | number>) {
    return { key: String(row[0]), type: types[row[1] as number] || '', flags: Number(row[2]) || 0, usage: Number(row[3]) || 0 };
  });
}

const SOFTWARE = /swiftshader|llvmpipe|softpipe|lavapipe|software|basic render|mesa offscreen/i;

/** WebGL 그리는 이 이름이 소프트웨어 그리기인가(소프트웨어 그리기는 초당 6~11장이라 탭을 숨긴다). */
export function isSoftwareRenderer(name: unknown): boolean {
  return SOFTWARE.test(String(name || ''));
}

/** 휴대폰인가 — 좁은 화면(768px 미만) 또는 거친 포인터 + 가리키기 없음(손가락 기기). */
export function isPhone(env?: ScreenEnv): boolean {
  const e: ScreenEnv = env || {};
  return Number(e.width) > 0 && Number(e.width) < 768 || (!!e.coarse && !e.hover);
}

/** 탭을 보일지 — {show, reason}(reason: 'phone' · 'no_webgl' · 'software' · null). */
export function canShow3d(env?: ScreenEnv): CanShow {
  const e: ScreenEnv = env || {};
  if (isPhone(e)) return { show: false, reason: 'phone' };
  if (!e.webgl) return { show: false, reason: 'no_webgl' };
  if (isSoftwareRenderer(e.renderer)) return { show: false, reason: 'software' };
  return { show: true, reason: null };
}
