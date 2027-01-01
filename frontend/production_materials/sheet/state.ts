/** 도면마다 넣은 자재를 셈한다. */
import type { Amount, Material, OpenSheet, Sheet, SheetState } from './types';

/** 합계와 배지에 쓰는 한 줄. */
interface UsedLine {
  name: string;
  unit: string;
  n: number;
  /** 늘 보이는 판재인지. 배지에서 판재는 장수로, 나머지는 줄 수로 센다. */
  board: boolean;
}

interface SentLine {
  material_id?: number;
  name?: string;
  unit?: string;
  model_no: string;
  qty: number;
}

export const round1 = (n: number): number => Math.round(n * 10) / 10;
/** 장과 m 는 0.5 씩, 개 · 롤 · 통은 1 씩 바꾼다. */
export const stepOf = (unit: string): number => (unit === '장' || unit === 'm' ? 0.5 : 1);
export const isEtc = (p: Material): boolean => p.name === '기타';
export const pinnedNow = (p: Material): boolean => p.pinned && p.active;

export const emptyState = (none: boolean): SheetState => ({ v: {}, added: [], free: [], dup: [], none });
export const stateOf = (ctx: OpenSheet, i = ctx.cur): SheetState => ctx.st[i] as SheetState;
export const sheetOf = (ctx: OpenSheet): Sheet => ctx.sheets[ctx.cur] as Sheet;
export const materialOf = (ctx: OpenSheet, id: number): Material | undefined => ctx.mats.find((p) => p.id === id);

/** 이 도면에 넣은 양. 아직 없으면 첫 모델 번호에 0 으로 만든다. */
export function amountOf(ctx: OpenSheet, p: Material, i = ctx.cur): Amount {
  return stateOf(ctx, i).v[p.id] ??= { model: isEtc(p) ? null : (p.models || [])[0] || '', n: 0 };
}

/** 줄로 보일 자재. 늘 보이는 것 뒤에 이 도면에 더한 것이 온다. */
export function shown(ctx: OpenSheet, i = ctx.cur): Material[] {
  const list = ctx.mats.filter(pinnedNow);
  for (const id of stateOf(ctx, i).added) {
    const p = materialOf(ctx, id);
    if (p && !list.includes(p)) list.push(p);
  }
  return list;
}

/** 서버에 저장된 도면을 창의 상태로 바꾼다. 같은 자재의 둘째 줄부터는 '다른 번호' 줄이 된다. */
export function fromSheet(ctx: OpenSheet, sheet: Sheet): SheetState {
  const s = emptyState(sheet.state === 'NONE');
  for (const l of sheet.lines || []) {
    if (l.material_id == null) {
      s.free.push({ name: l.name, unit: l.unit, model: l.model_no || '', n: l.qty });
      continue;
    }
    const p = materialOf(ctx, l.material_id) ?? keepRemoved(ctx, { ...l, material_id: l.material_id });
    if (s.v[p.id]) {
      s.dup.push({ pid: p.id, model: l.model_no || '', n: l.qty });
      continue;
    }
    s.v[p.id] = { model: l.model_no || (isEtc(p) ? null : ''), n: l.qty };
    if (!pinnedNow(p)) s.added.push(p.id);
  }
  return s;
}

/** 본사 목록에서 사라진 자재라도 이미 넣은 도면에서는 보이게 한다. */
function keepRemoved(ctx: OpenSheet, l: { material_id: number; name: string; category: string; unit: string }): Material {
  const p = { id: l.material_id, name: l.name, category: l.category, unit: l.unit, models: [], pinned: false, active: false };
  ctx.mats.push(p);
  return p;
}

/** 저장할 내용. 수량이 0 인 줄은 뺀다. */
export function payload(ctx: OpenSheet, i = ctx.cur): { lines: SentLine[]; none: boolean } {
  const s = stateOf(ctx, i);
  if (s.none) return { lines: [], none: true };
  const listed = shown(ctx, i).map((p) => ({ material_id: p.id, model_no: s.v[p.id]?.model || '', qty: s.v[p.id]?.n ?? 0 }));
  const others = s.dup.map((x) => ({ material_id: x.pid, model_no: x.model || '', qty: x.n }));
  const free = s.free.map((e) => ({ name: e.name, unit: e.unit, model_no: (e.model || '').trim(), qty: e.n }));
  return { lines: [...listed, ...others, ...free].filter((line) => line.qty > 0), none: false };
}

export const signature = (ctx: OpenSheet, i = ctx.cur): string => JSON.stringify(payload(ctx, i));

/** 지금 도면에 저장하지 않은 것이 있는지. */
export const isDirty = (ctx: OpenSheet): boolean => ctx.sheets.length > 0 && ctx.base[ctx.cur] !== signature(ctx);

/** 저장을 보낸 뒤 더 고친 도면. 넘어가며 버린 도면은 고친 것이 아니다. */
export function editedSince(ctx: OpenSheet, at: number, sent: string): Map<string, SheetState> {
  const edited = ctx.sheets.flatMap((sheet, i): [string, SheetState][] => {
    const s = stateOf(ctx, i);
    const now = signature(ctx, i);
    const same = now === (i === at ? sent : ctx.base[i]) || (s.back && now === ctx.base[i]);
    return same ? [] : [[sheet.ident, s]];
  });
  return new Map(edited);
}

export function usedLines(ctx: OpenSheet, i: number): UsedLine[] {
  const s = stateOf(ctx, i);
  if (s.none) return [];
  const listed = (p: Material | undefined, n = 0): UsedLine[] =>
    p ? [{ name: p.name, unit: p.unit, n, board: pinnedNow(p) && p.category === 'BOARD' }] : [];
  return [
    ...shown(ctx, i).flatMap((p) => listed(p, s.v[p.id]?.n)),
    ...s.dup.flatMap((x) => listed(materialOf(ctx, x.pid), x.n)),
    ...s.free.map((e) => ({ name: e.name, unit: e.unit, n: e.n, board: false })),
  ].filter((line) => line.n);
}
