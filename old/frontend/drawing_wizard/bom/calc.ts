/**
 * 자재표 계산. 화면은 건드리지 않는다. 넣은 값과 규칙의 숫자로 [SR] · [EP] · [DOOR] · [옷봉] · [마이다] 줄을 낸다. 시트에 친 자재표와 맞춰 보는 일은 `compare.ts` 가 한다.
 * 식에 들어가는 숫자(`BomRules`)는 서버 설정에서 받는다. 옆벽 SR 은 넣은 값을 그대로 적고, 보조목은 규칙이 없어 계산하지 않는다.
 */
import type { CalcInputs, CalcModule, Product, SheetCalc } from '../core/types';
import type { BomRules } from './rules';

export type Section = 'SR' | 'EP' | 'DOOR' | '옷봉' | '마이다';
/** 계산해 낸 줄. 칸이 바뀔 때마다 앞에 머리글 줄(`head`)이 온다. */
export interface CutLine {
  sec: Section;
  text: string;
  a: number;
  /** 옷봉처럼 길이 하나로 적는 줄은 null 이다. */
  b: number | null;
  q: number;
  /** 어떻게 셈했는지 적은 글. */
  why: string;
  /** 피닉스바 문에만 있다. 손잡이 개수. */
  ea?: number;
  head?: undefined;
}
export type CalcLine = { head: Section } | CutLine;

export const LINES: CalcInputs['line'][] = ['mold', 'nomold', 'slide', 'other'];
export const LINE_NAMES: Record<CalcInputs['line'], string> = { mold: '몰딩 여닫이', nomold: '무몰딩 여닫이', slide: '슬라이딩', other: '냉장고장·그 밖' };
export const HANDLES: CalcInputs['handle'][] = ['phoenix', 'other'];
export const NOMOLD: CalcInputs['nomold'][] = ['ceiling', 'std'];
const NUMBERS = { W: 20000, D: 2000, H: 5000, zone: 3000, door_h: 5000, ep: 4, sr_l: 1000, sr_r: 1000 };
const MOD_NUMBERS = { w: 5000, doors: 4, drawers: 6, rods: 3 };
const MAX_MODS = 24;
const MAX_OUT = 2000;
const MAX_BYTES = 4000;
const RULES_RE = /^[A-Za-z0-9._-]{1,16}$/;

/** 저장돼 있던 그대로라 아직 살피지 않은 값. */
type Raw = Record<string, unknown>;

function pick<T>(v: unknown, list: T[], def: T): T { return list.indexOf(v as T) >= 0 ? v as T : def; }

function int(v: unknown, hi: number): number {
  const n = Math.round(Number(v));
  return isFinite(n) ? Math.max(0, Math.min(hi, n)) : 0;
}

function bytes(o: SheetCalc): number {
  const s = JSON.stringify(o);
  return typeof TextEncoder === 'function' ? new TextEncoder().encode(s).length : s.length * 3;
}

/** 정한 칸만 정한 차례로 담는다. */
function cleanInputs(src: Raw): CalcInputs {
  const inp = {
    line: pick(src.line, LINES, 'mold'), handle: pick(src.handle, HANDLES, 'other'), nomold: pick(src.nomold, NOMOLD, 'ceiling')
  } as CalcInputs;
  (Object.keys(NUMBERS) as (keyof typeof NUMBERS)[]).forEach(function (k) { inp[k] = int(src[k], NUMBERS[k]); });
  inp.mods = (Array.isArray(src.mods) ? src.mods as (Raw | null | undefined)[] : []).slice(0, MAX_MODS).map(function (m) {
    const out = {} as CalcModule;
    (Object.keys(MOD_NUMBERS) as (keyof CalcModule)[]).forEach(function (k) { out[k] = int(m && m[k], MOD_NUMBERS[k]); });
    return out;
  });
  return inp;
}

/** 저장하기 바로 앞에 다듬는다. 서버가 늘 받아 주는 모양으로만 돌려주고, 쓸 수 없는 값이면 null 이다. */
export function sanitize(calcValue: unknown): SheetCalc | null {
  if (!calcValue || typeof calcValue !== 'object') { return null; }
  const c = calcValue as Raw;
  const res: SheetCalc = { in: cleanInputs((c.in && typeof c.in === 'object') ? c.in as Raw : {}), mode: c.mode === 'insert' ? 'insert' : 'shadow' };
  if (typeof c.rules === 'string' && RULES_RE.test(c.rules)) { res.rules = c.rules; }
  if (typeof c.out === 'string') { res.out = c.out.slice(0, MAX_OUT); }
  if (bytes(res) > MAX_BYTES) { delete res.out; }   // 계산 글자는 입력값으로 다시 만들 수 있다
  return res;
}

/** 제품 규격 'W×D×H' 글자에서 폭·깊이·높이. 못 읽으면 null. */
export function parseSpec(spec: string | null | undefined): { W: number; D: number; H: number } | null {
  const m = /(\d{3,5})\s*[×xX*]\s*(\d{2,4})\s*[×xX*]\s*(\d{3,4})/.exec(String(spec || ''));
  return m ? { W: Number(m[1]), D: Number(m[2]), H: Number(m[3]) } : null;
}

export function guessLine(name: string | undefined): CalcInputs['line'] {
  const n = String(name || '');
  if (/슬라이딩/.test(n)) { return 'slide'; }
  if (/무몰딩/.test(n)) { return 'nomold'; }
  if (/몰딩/.test(n)) { return 'mold'; }
  if (/냉장고|주방|싱크|키큰/.test(n)) { return 'other'; }
  return 'mold';
}

export function guessHandle(name: string | undefined): CalcInputs['handle'] { return /피닉스/.test(String(name || '')) ? 'phoenix' : 'other'; }

/** 제품(이름·규격)으로 미리 채운 입력값. 모듈은 비워 둔다. */
export function emptyInputs(rules: BomRules | null, product: Partial<Product> | null): CalcInputs {
  const p: Partial<Product> = product || {};
  const wdh = parseSpec(p.spec) || { W: 0, D: 0, H: 0 };
  return {
    line: guessLine(p.name), handle: guessHandle(p.name), nomold: 'ceiling',
    W: wdh.W, D: wdh.D, H: wdh.H, zone: (rules && rules.drawer_zone) || 0, door_h: 0, ep: 0, sr_l: 0, sr_r: 0, mods: []
  };
}

/* ---- 계산식 ---- */
// 근거 글에 붙이는 규칙 이름(규칙 창 칸 이름을 줄인 것). 숫자만 있으면 무슨 규칙인지 모른다.
const RULE_NAMES = {
  door_gap_phoenix_pair: '쌍문 틈', door_gap_other_pair: '쌍문 틈', door_gap_phoenix_single: '외짝 틈',
  door_gap_other_single: '외짝 틈', door_ceiling_margin: '띄울 높이', nomold_cut: '무몰딩 빼기',
  rod_cut: '옷봉 빼기', maida_w_cut: '폭 빼기', maida_h_cut: '높이 빼기', sr_small_gap: '작은 틈 기준',
  sr_minus: '틈 빼기', sheet_len: '판 길이', ep_plus_hinged: '여닫이 더하기'
};

function rn(r: BomRules, key: keyof typeof RULE_NAMES): string { return RULE_NAMES[key] + ' ' + r[key]; }

/** 문 높이나 폭 하나와, 어떻게 셈했는지 적은 글. */
interface Height { h: number; why: string }
interface Width { w: number; why: string }

function doorHeight(s: CalcInputs, r: BomRules): Height {
  if (s.door_h > 0) { return { h: s.door_h, why: '직접 넣은 값' }; }
  if (s.line === 'nomold' && s.nomold === 'ceiling') {
    return { h: Math.floor((s.H - r.nomold_cut) / r.nomold_step) * r.nomold_step,
      why: '천장 ' + s.H + ' − ' + rn(r, 'nomold_cut') + ' → ' + r.nomold_step + ' 단위 내림' };
  }
  const std = r.door_std_heights;
  const ok = std.filter(function (h) { return h <= s.H - r.door_ceiling_margin; });
  return { h: (ok.length ? ok[ok.length - 1] : std[0])!,
    why: '표준 문 중 천장 ' + s.H + ' − ' + rn(r, 'door_ceiling_margin') + ' 이하에서 가장 큰 것' + (s.line === 'other' ? '(냉장고장·그 밖은 추정)' : '') };
}

function doorWidth(w: number, n: number, s: CalcInputs, r: BomRules): Width {
  if (s.line === 'slide') { return { w: w, why: '슬라이딩 문 = 모듈 폭 ' + w }; }
  const key = `door_gap_${s.handle === 'phoenix' ? 'phoenix' : 'other'}_${n === 1 ? 'single' : 'pair'}` as const;
  if (n === 1) { return { w: w - r[key], why: w + ' − ' + rn(r, key) }; }
  return { w: Math.floor((w - r[key]) / n), why: '(' + w + ' − ' + rn(r, key) + ') ÷ ' + n + ' 내림' };
}

interface Cut { a: number; b: number | null; q: number; why: string }
/** 크기가 같은 것끼리 모은 것. 이름은 '폭*길이' 다. */
type Cuts = Record<string, Cut>;

function add(map: Cuts, a: number, b: number | null, qty: number, why: string): void {
  const key = b == null ? String(a) : a + '*' + b;
  const cut = map[key] || (map[key] = { a: a, b: b, q: 0, why: why });
  cut.q += qty;
}

interface ModuleCuts { door: Cuts; maida: Cuts; rod: Cuts }

/** 모듈 하나의 문 · 마이다 · 옷봉. `zone` 은 서랍 칸의 높이다. */
function addModule(to: ModuleCuts, m: CalcModule, s: CalcInputs, r: BomRules, dh: Height | null, zone: number): void {
  if (!(m.w > 0)) { return; }
  if (m.doors > 0 && dh) {
    const dw = doorWidth(m.w, s.line === 'slide' ? 1 : m.doors, s, r);
    const withDrawer = m.drawers > 0 && s.line !== 'slide';
    add(to.door, dw.w, withDrawer ? dh.h - zone : dh.h, m.doors,
      dw.why + (withDrawer ? ' · 높이 ' + dh.h + ' − 서랍 칸 ' + zone : ' · 높이: ' + dh.why));
  }
  if (m.drawers > 0) {
    add(to.maida, m.w - r.maida_w_cut, Math.round(zone / m.drawers - r.maida_h_cut), m.drawers,
      '(' + m.w + ' − ' + rn(r, 'maida_w_cut') + ') × (' + zone + ' ÷ ' + m.drawers + ' − ' + rn(r, 'maida_h_cut') + ')');
  }
  if (m.rods > 0) { add(to.rod, m.w - r.rod_cut, null, m.rods, m.w + ' − ' + rn(r, 'rod_cut')); }
}

/** 문 위에 남는 틈을 채우는 SR. */
function addTopFiller(sr: Cuts, s: CalcInputs, r: BomRules, dh: Height | null): void {
  if (!(dh && s.H > 0 && s.W > 0 && s.H - dh.h > 0)) { return; }
  const gap = s.H - dh.h, q = Math.ceil(s.W / r.sheet_len);
  const small = gap <= r.sr_small_gap;
  const top = small ? r.sr_small_value : Math.ceil((gap - r.sr_minus) / r.sr_step) * r.sr_step;
  add(sr, top, r.sheet_len, q, (small ? '위 틈 ' + gap + '(' + rn(r, 'sr_small_gap') + ' 이하) → ' + top
    : '위 틈 ' + gap + ' − ' + rn(r, 'sr_minus') + ' → ' + r.sr_step + ' 단위 올림') + ' · 폭 ' + s.W + ' ÷ ' + rn(r, 'sheet_len') + ' 올림 ' + q + '장');
}

/** 드러난 옆면을 덮는 EP. */
function addEndPanels(ep: Cuts, s: CalcInputs, r: BomRules): void {
  if (!(s.ep > 0 && s.D > 0)) { return; }
  const plus = (s.line === 'mold' || s.line === 'nomold') ? r.ep_plus_hinged : 0;
  add(ep, s.D + plus, r.sheet_len, s.ep, '깊이 ' + s.D + (plus ? ' + ' + rn(r, 'ep_plus_hinged') : ' 그대로') + ' · ' + rn(r, 'sheet_len'));
}

/** 머리글 한 줄과 그 아래 줄들. 낼 것이 없으면 머리글도 없다. */
function sectionLines(head: Section, map: Cuts, sorter: (x: Cut, y: Cut) => number, isPhoenix: boolean): CalcLine[] {
  const rows = Object.values(map);
  if (!rows.length) { return []; }
  const out: CalcLine[] = [{ head: head }];
  rows.sort(sorter).forEach(function (e) {
    const item: CutLine = { sec: head, text: (e.b == null ? e.a : e.a + '*' + e.b) + '=' + e.q, a: e.a, b: e.b, q: e.q, why: e.why };
    if (head === 'DOOR' && isPhoenix) { item.ea = Math.ceil(e.q / 2); }
    out.push(item);
  });
  return out;
}

/** 넣은 값과 규칙의 숫자로 자재표 줄을 낸다. */
export function calc(s: CalcInputs | null, r: BomRules | null): CalcLine[] {
  if (!s || !r) { return []; }
  const dh = (s.H > 0 || s.door_h > 0) ? doorHeight(s, r) : null;
  const zone = s.zone > 0 ? s.zone : r.drawer_zone;
  const door: Cuts = {}, rod: Cuts = {}, maida: Cuts = {}, sr: Cuts = {}, ep: Cuts = {};
  (s.mods || []).forEach(function (m) { addModule({ door, maida, rod }, m, s, r, dh, zone); });
  addTopFiller(sr, s, r, dh);
  [s.sr_l, s.sr_r].forEach(function (g) { if (g > 0) { add(sr, g, r.sheet_len, 1, '옆벽 SR(넣은 값)'); } });
  addEndPanels(ep, s, r);
  const isPhoenix = s.handle === 'phoenix';
  return [
    ...sectionLines('SR', sr, function (x, y) { return x.a - y.a; }, isPhoenix),
    ...sectionLines('EP', ep, function (x, y) { return x.a - y.a; }, isPhoenix),
    ...sectionLines('DOOR', door, function (x, y) { return (y.b! - x.b!) || (y.a - x.a); }, isPhoenix),
    ...sectionLines('옷봉', rod, function (x, y) { return y.a - x.a; }, isPhoenix),
    ...sectionLines('마이다', maida, function (x, y) { return (y.a - x.a) || (y.b! - x.b!); }, isPhoenix),
  ];
}

export function toText(lines: CalcLine[] | null): string {
  const t: string[] = [];
  (lines || []).forEach(function (l) {
    if (l.head) { t.push('[' + l.head + ']'); return; }
    t.push(l.text);
    if (l.ea) { t.push('ㄴ피닉스바 ' + l.ea + 'EA'); }
  });
  return t.join('\n');
}
