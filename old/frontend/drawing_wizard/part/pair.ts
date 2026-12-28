/**
 * 주방 도면의 짝 규칙. 앞모습이나 입체 그림이 두 장이면 빗금이 많은 쪽을 내부, 적은 쪽을 도어로 본다.
 * 주방 도면은 도어를 그린 그림과 안쪽을 그린 그림이 짝으로 오기 때문이다.
 */
import type { Part, PartLabel } from '../core/types';
import { UNSURE } from './ai';
import { readSmall, type Picture } from './pixels';

type View = '정면' | '입체';

export interface PairItem {
  id: string;
  /** 지금 이름. */
  label: PartLabel;
  ai?: PartLabel;
  conf?: number;
  /** 빗금 세기. 재지 못한 그림은 숫자가 아니다. */
  hatch?: number | null;
}

export interface NamedPicture { id: string; label: PartLabel }

const VIEWS: View[] = ['정면', '입체'];
const DOORIN: (string | undefined)[] = ['정면·내부', '정면·도어', '입체·내부', '입체·도어'];
const MIN_GAP = 0.05;
const MAX_SIDE = 1600; // 큰 그림은 줄여서 센다(두 장을 같은 식으로 세므로 순서는 거의 그대로)

/** 주방 제품인가. 냉장고장은 이름에 '주방' 이 들어도 아니다. */
export function isKitchen(text: string | null | undefined): boolean {
  const t = String(text || '');
  if (/냉장고/.test(t)) { return false; }
  return /부엌|주방|싱크|아일랜드|하부장|상부장|홈카페|홈바/.test(t);
}

/** 내부와 도어로 갈리는 그림이면 그 보기, 아니면 null. */
function viewOf(label: PartLabel | undefined): View | null {
  const v = String(label || '').split('·')[0];
  return DOORIN.indexOf(label) >= 0 ? VIEWS.find((view) => view === v) || null : null;
}

/** 모델 짐작 그대로의 이름표(확신이 문턱 아래면 미분류). */
function baseLabel(it: { ai?: PartLabel; conf?: number }, threshold: number): PartLabel | undefined {
  return (typeof it.conf === 'number' && it.conf >= threshold) ? it.ai : UNSURE;
}

/** 짝 규칙까지 거친 이름. 짝이 아니거나 빗금 차이가 작으면 모델 짐작 그대로다. */
export function pairLabels(items: PairItem[], threshold: number): NamedPicture[] {
  const th = typeof threshold === 'number' ? threshold : 0.5;
  const groups: { [view in View]?: PairItem[] } = {};
  const out: NamedPicture[] = items.map(function (it) {
    const view = viewOf(it.ai);
    if (!view) { return { id: it.id, label: it.label }; }
    (groups[view] = groups[view] || []).push(it);
    return { id: it.id, label: baseLabel(it, th)! };
  });
  const byId: Record<string, NamedPicture> = {};
  out.forEach(function (o) { byId[o.id] = o; });
  (Object.keys(groups) as View[]).forEach(function (view) {
    const [a, b, more] = groups[view]!;
    if (!a || !b || more || typeof a.hatch !== 'number' || typeof b.hatch !== 'number') { return; }
    if (Math.abs(a.hatch - b.hatch) < MIN_GAP) { return; }
    const hi = a.hatch > b.hatch ? a : b;
    const lo = hi === a ? b : a;
    byId[hi.id]!.label = `${view}·내부`;
    byId[lo.id]!.label = `${view}·도어`;
  });
  return out;
}

/** 짝 규칙이 정한 이름인가 — AI 이름표인데 모델 짐작 그대로(확신이 문턱 아래면 미분류)와 다르다. */
export function pairChanged(part: Part | null | undefined, threshold: number): boolean {
  if (!part || part.src !== 'ai' || !viewOf(part.ai)) { return false; }
  return part.label !== baseLabel(part, typeof threshold === 'number' ? threshold : 0.5);
}

/** 짝이 풀려 규칙이 붙였던 이름이 모델 짐작으로 되돌아간 그림이 있으면 안내 글, 없으면 ''.
    items = pairLabels 에 넣은 것(label = 바꾸기 전 이름), next = pairLabels 결과. */
export function releaseNote(items: PairItem[], next: NamedPicture[], threshold: number): string {
  const th = typeof threshold === 'number' ? threshold : 0.5;
  const after: Record<string, PartLabel> = {}, counts: { [view in View]?: number } = {};
  next.forEach(function (n) { after[n.id] = n.label; });
  items.forEach(function (it) {
    const v = viewOf(it.ai);
    if (v) { counts[v] = (counts[v] || 0) + 1; }
  });
  const freed = items.find(function (it) {
    const base = baseLabel(it, th);
    return viewOf(it.ai) && it.label !== base && after[it.id] === base;
  });
  const hit = freed && viewOf(freed.ai);
  if (!hit) { return ''; }
  const n = counts[hit]!;
  if (n >= 3) {
    return '주방 ' + (hit === '정면' ? '앞모습' : '입체 그림') + '이 ' + (n === 3 ? '세 장' : n + '장') +
      '이 되어 짝 규칙을 풀었어요 — 종류를 확인해 주세요';
  }
  return '주방 짝이 맞지 않아 짝 규칙을 풀었어요 — 종류를 확인해 주세요';
}

/** 잉크 가운데 옅은 회색(빗금)의 비율. */
export function hatchFromPixels(rgba: ArrayLike<number>, w: number, h: number): number {
  let ink = 0, mid = 0, n = w * h;
  for (let i = 0; i < n; i++) {
    const k = i * 4;
    const g = (rgba[k]! * 299 + rgba[k + 1]! * 587 + rgba[k + 2]! * 114) / 1000;
    if (g < 230) { ink += 1; }
    if (g >= 150 && g <= 215) { mid += 1; }
  }
  return mid / Math.max(1, ink);
}

/** 불러온 그림(같은 출처) → 빗금 세기. 흰 바탕에 그려 투명 부분은 흰색으로 센다. 실패하면 null. */
export function hatchFromImage(img: Picture): number | null {
  try {
    const small = readSmall(img, MAX_SIDE, false);
    return small && Math.round(hatchFromPixels(small.data, small.w, small.h) * 1000) / 1000;
  } catch (e) {
    return null;
  }
}
