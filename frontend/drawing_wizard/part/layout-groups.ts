/** 그림을 종류와 크기로 묶는다. 크기가 같은 두 장은 내부와 도어 짝으로 보고 떨어지지 않게 함께 놓는다. */
import type { Member } from './pack';

/** 자동 배치에 넣는 그림. */
export interface LayoutPicture extends Member {
  /** 그림 종류. 없으면 미분류다. */
  label?: string;
  /** 놓는 순서. 없으면 적힌 차례다. */
  order?: number;
  /** 원본에서 잰 치수 글자 높이(px). 0 이면 모른다. */
  tx?: number;
}

/** 놓는 자리로 가른 종류. 정면 · 입체 · 미분류 · 평면 · 서랍과 부품 · 사진. */
export type Kind = 'front' | 'iso' | 'other' | 'plan' | 'small' | 'photo';

export interface Item extends Required<LayoutPicture> {
  /** 받은 차례. 순서가 같을 때 가른다. */
  seq: number;
  kind: Kind;
  /** 서랍이나 부품으로 짐작했지만 크기가 같은 짝이 있어 큰 그림으로 올린 것. */
  promoted?: boolean;
}

/** 떨어지지 않게 함께 놓는 그림. 짝이면 왼쪽이 내부, 오른쪽이 도어다. */
export interface Unit { kind: Kind; members: Item[]; order: number }

/** 그림 id 마다, 짝을 보고 짐작한 이름표. */
export type Guess = Record<string, string>;

export interface Groups {
  /** 정면 · 입체 · 미분류. 이것을 짝지은 것이 `units` 다. */
  main: Item[];
  plan: Item[];
  small: Item[];
  photo: Item[];
  all: Item[];
  guess: Guess;
  units: Unit[];
}

const FRONT: Record<string, number> = { '정면·내부': 1, '정면·도어': 1, '사이드뷰': 1 }; // 사이드뷰는 정면 줄에
const ISO: Record<string, number> = { '입체·내부': 1, '입체·도어': 1 };

function sameSize(a: Member, b: Member): boolean {
  return Math.abs(a.nw - b.nw) <= 0.02 * Math.max(a.nw, b.nw) && Math.abs(a.nh - b.nh) <= 0.02 * Math.max(a.nh, b.nh);
}

/** 짝에서 서는 자리. 내부 0 · 모름 1 · 도어 2. */
function side(it: Item): number { return /내부$/.test(it.label) ? 0 : (/도어$/.test(it.label) ? 2 : 1); }

/** 묶음에서 가장 높은 그림의 원본 높이. */
export function unitH(u: { members: Item[] }): number { return Math.max.apply(null, u.members.map(function (m) { return m.nh; })); }

const RANK: Record<Kind, number> = { front: 0, iso: 1, other: 2, plan: 3, small: 4, photo: 5 };

/** 큰 그림으로 올린 it 의 이름을 짝의 반대쪽으로 짐작한다. 짝의 이름도 모르면 짐작하지 않는다. */
function guessName(it: Item, partner: Item, guess: Guess): void {
  if (!it.promoted || side(partner) === 1) { return; }
  guess[it.id] = (it.kind === 'front' ? '정면·' : '입체·') + (side(partner) === 0 ? '도어' : '내부');
}

/** 같은 크기 짝 묶기 — 올린 순서가 가장 가까운 것, 내부+내부·도어+도어는 짝이 아니다.
    부품·서랍으로 짐작했다가 짝으로 올린 그림(promoted)은 짝의 반대쪽 이름을 guess 에 적는다. */
function pairUp(main: Item[], guess: Guess): Unit[] {
  const used: Record<number, boolean> = {}, units: Unit[] = [];
  main.forEach(function (m, i) {
    if (used[i]) { return; }
    used[i] = true;
    let best = -1;
    main.forEach(function (p, j) {
      if (used[j] || p.kind !== m.kind || !sameSize(p, m)) { return; }
      if (side(m) !== 1 && side(m) === side(p)) { return; }
      if (best < 0 || Math.abs(p.order - m.order) < Math.abs(main[best]!.order - m.order)) { best = j; }
    });
    let members = [m];
    const b = main[best];
    if (b) {
      used[best] = true;
      members = side(b) < side(m) ? [b, m] : [m, b];
      guessName(m, b, guess);
      guessName(b, m, guess);
    }
    units.push({ kind: m.kind, members: members, order: m.order });
  });
  return units.sort(function (a, b) { return (RANK[a.kind] - RANK[b.kind]) || (a.order - b.order); });
}

/** 놓는 순서로 줄 세운 그림. 크기를 모르는 것은 뺀다. */
function sorted(items: readonly (LayoutPicture | null)[] | null | undefined): Item[] {
  return (items || []).filter(function (it) { return !!it && it.nw > 0 && it.nh > 0; }).map(function (it, i): Item {
    const { id, nw, nh, label, order, tx } = it!;
    return { id: id, nw: nw, nh: nh, label: String(label || '미분류'), seq: i, kind: 'other',
      order: order !== undefined && isFinite(order) ? order : i, tx: tx && tx > 0 ? tx : 0 };
  }).sort(function (a, b) { return (a.order - b.order) || (a.seq - b.seq); });
}

/** 정면 · 입체 말고 이름만으로 정해지는 종류. 여기에 없으면 사진으로 본다. */
const PLAIN: Record<string, Kind> = { '미분류': 'other', '평면·상판': 'plan', '탑뷰': 'plan', '서랍 단면': 'small', '부품 상세': 'small' };

/** 이름을 모르거나 서랍 · 부품으로 짐작한 그림이라도 크기가 같은 정면 · 입체 그림(twin)이 있으면 그것을 따른다. */
function kindOf(it: Item, twin: Item | undefined, frontH: number[]): Kind {
  if (FRONT[it.label]) { return 'front'; }
  if (ISO[it.label]) { return 'iso'; }
  const plain = PLAIN[it.label] || 'photo';
  if (twin && (plain === 'other' || plain === 'small')) { return FRONT[twin.label] ? 'front' : 'iso'; }
  const tallAsFront = frontH.some(function (h) { return Math.abs(it.nh - h) <= 0.03 * h; });
  return plain === 'other' && tallAsFront ? 'front' : plain;
}

/** 종류별 무리로 가르고 큰 그림은 짝까지 짓는다. */
export function groups(items: readonly (LayoutPicture | null)[] | null | undefined): Groups {
  const list = sorted(items);
  const known = list.filter(function (it) { return FRONT[it.label] || ISO[it.label]; });
  const frontH = known.filter(function (k) { return FRONT[k.label]; }).map(function (k) { return k.nh; });
  const g: Groups = { main: [], plan: [], small: [], photo: [], all: list, guess: {}, units: [] };
  list.forEach(function (it) {
    it.kind = kindOf(it, known.find(function (k) { return k !== it && sameSize(k, it); }), frontH);
    if (it.kind === 'plan' || it.kind === 'small' || it.kind === 'photo') { g[it.kind].push(it); return; }
    it.promoted = PLAIN[it.label] === 'small';
    g.main.push(it);
  });
  g.photo.sort(function (a, b) {
    return (Number(a.label === '그림 아님') - Number(b.label === '그림 아님')) || (a.order - b.order) || (a.seq - b.seq);
  });
  g.units = pairUp(g.main, g.guess);
  return g;
}
