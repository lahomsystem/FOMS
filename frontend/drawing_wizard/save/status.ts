/** 저장 상태를 알리는 글과, 전달본이 지금 그림과 같은지 가리는 지문. */
import type { Sheet } from '../core/types';

/** 시트 id 마다 그림 지문 하나. */
type Sigs = Record<string, string>;

/** 저장 상태 표시가 보는 것. 모두 지금 시트의 것이다. */
interface SaveState {
  canSave?: boolean;
  saving?: boolean;
  failed?: boolean;
  dirty?: boolean;
  /** 자동 저장이 멈췄다. */
  paused?: boolean;
  savedAt?: Date | null;
  savedAuto?: boolean;
  /** 전달본이 있다. */
  queued?: boolean;
  /** 전달본을 넣은 때. 'YYYY-MM-DD HH:MM' 이다. */
  queuedAt?: string;
  /** 넣은 뒤 고치지 않았다. 모르면 고치지 않은 것으로 본다. */
  queuedFresh?: boolean;
  now?: Date;
  /** 전달 대기함 목록을 받았다. 빠지면 받은 것으로 본다. */
  boxKnown?: boolean;
  /** 막 불러와 안 고쳤다. 저장한 때가 없어도 작업 내용은 서버에 있다. */
  onServer?: boolean;
}

/** 저장 상태 표시. `label` 이 비면 숨긴다. */
interface Chip { label: string; kind: string; title: string }

const NOT_IN_BOX = '이 시트는 아직 전달 대기함에 없어요 — [저장]을 누르면 들어가요.';

function two(n: number): string { return (n < 10 ? '0' : '') + n; }

function hhmm(d: Date): string { return two(d.getHours()) + ':' + two(d.getMinutes()); }

/** 전달 대기함 시각('YYYY-MM-DD HH:MM', 서버 한국 시각) → 오늘이면 'HH:MM', 아니면 'M/D'. 못 읽으면 ''. */
export function atText(at: unknown, now?: Date): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(String(at || ''));
  if (!m) { return ''; }
  const d = (now instanceof Date) ? now : new Date();
  const today = d.getFullYear() === +m[1]! && d.getMonth() + 1 === +m[2]! && d.getDate() === +m[3]!;
  return today ? (m[4] + ':' + m[5]) : (+m[2]! + '/' + +m[3]!);
}

const HIDDEN: Chip = { label: '', kind: '', title: '' };

/** 저장하지 못했거나 아직 안 한 것. 모두 저장했으면 null 이다. */
function unsavedChip(st: SaveState): Chip | null {
  if (st.saving) { return { label: '저장 중…', kind: 'saving', title: '저장하는 중이에요.' }; }
  if (st.failed) { return { label: '저장 실패', kind: 'failed', title: '저장하지 못했어요. 알림의 [다시 시도]나 [저장]을 눌러 주세요.' }; }
  if (!st.dirty) { return null; }
  if (st.paused) { return { label: '저장 안 됨 · 자동 저장 멈춤', kind: 'paused', title: '자동 저장이 멈췄어요. [저장]을 눌러 주세요.' }; }
  return { label: '저장 안 됨', kind: 'dirty', title: '고친 내용이 아직 저장되지 않았어요(45초마다 자동 저장).' };
}

/** 저장한 때. 이 창에서 저장한 적이 없으면 ''. */
function savedTime(st: SaveState): string { return (st.savedAt instanceof Date) ? hhmm(st.savedAt) : ''; }

function savedHow(st: SaveState): string { return st.savedAuto ? '자동 저장됐어요.' : '저장됐어요.'; }

/** 전달본이 있는 시트. */
function queuedChip(st: SaveState): Chip {
  const saved = savedTime(st), savedNote = saved ? (' 작업 내용은 ' + saved + '에 ' + savedHow(st)) : '';
  const q = atText(st.queuedAt, st.now);
  if (st.queuedFresh !== false) {
    return { label: '전달 대기함' + (q ? ' ' + q : ''), kind: 'queued',
      title: '이 시트 그림이 전달 대기함에 있어요' + (st.queuedAt ? '(' + st.queuedAt + ' 넣음)' : '') + '.' + savedNote };
  }
  return { label: '전달본 예전 것', kind: 'stale',
    title: '전달 대기함에는 ' + (q ? q + '에 ' : '') + '넣은 그림이 있어요. 그 뒤 고친 내용은 [저장]을 눌러야 들어가요.' + savedNote };
}

/** 전달 대기함을 읽지 못했을 때. 작업 내용만 말하고, 전달본이 있다 없다는 말하지 않는다. */
function unknownBoxChip(st: SaveState): Chip {
  const saved = savedTime(st);
  if (!saved) { return { ...HIDDEN }; }
  return { label: (st.savedAuto ? '자동 저장 ' : '작업 저장 ') + saved, kind: 'saved',
    title: '작업 내용이 ' + saved + '에 ' + savedHow(st) + ' 전달 대기함은 아직 확인하지 못했어요.' };
}

/** 저장은 했고 전달본은 없는 시트. */
function notQueuedChip(st: SaveState): Chip {
  const saved = savedTime(st);
  if (!saved) {
    // 막 열었다. 저장한 때가 없어도 '전달본 없음'이라고 한다. 그러지 않으면 처음 고칠 때 표시가 새로 생긴다.
    return st.onServer ? { label: '전달본 없음', kind: 'none', title: '작업 내용은 저장돼 있어요. ' + NOT_IN_BOX } : { ...HIDDEN };
  }
  if (st.savedAuto) { return { label: '자동 저장 ' + saved, kind: 'saved', title: '작업 내용이 ' + saved + '에 자동 저장됐어요. ' + NOT_IN_BOX }; }
  return { label: '전달본 없음', kind: 'none', title: '작업 내용은 ' + saved + '에 저장됐어요. ' + NOT_IN_BOX };
}

/** 머리 줄에 보일 저장 상태. */
export function chip(st: SaveState): Chip {
  if (!st.canSave) { return { ...HIDDEN }; }
  const unsaved = unsavedChip(st);
  if (unsaved) { return unsaved; }
  if (st.queued) { return queuedChip(st); }
  return st.boxKnown === false ? unknownBoxChip(st) : notQueuedChip(st);
}

/** 받침 따라 '을'/'를'. 끝의 따옴표·괄호·점은 건너뛴다. 숫자·영문은 읽는 소리로, 모르면 '을(를)'. */
export function objJosa(word: unknown): string {
  const s = String(word == null ? '' : word).replace(/[\s'"‘’“”()[\]{}<>.,!?~·…-]+$/, '');
  if (!s) { return '을(를)'; }
  const ch = s.charAt(s.length - 1);
  const code = ch.charCodeAt(0);
  if (code >= 0xAC00 && code <= 0xD7A3) { return ((code - 0xAC00) % 28) ? '을' : '를'; }
  if (/[0-9]/.test(ch)) { return '013678'.indexOf(ch) >= 0 ? '을' : '를'; }   // 영·일·삼·육·칠·팔
  if (/[a-z]/i.test(ch)) { return /[lmnr]/i.test(ch) ? '을' : '를'; }          // 엘·엠·엔·알
  return '을(를)';
}

/** 글 → 짧은 지문(53비트 섞기 + 길이). 시트 글 전체를 들고 있지 않으려고 줄인다. */
function digest(str: string): string {
  let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
  for (let i = 0; i < str.length; i++) {
    const ch = str.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return str.length.toString(36) + '.' + (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
}

type Canon = (sheet: Sheet) => unknown;
let canon: Canon | null = null;

/** 시트를 저장하는 모양으로 바꾸는 함수를 받는다. 새로 만든 시트와 다시 불러온 시트는 화면 안의 칸이 조금 달라도
    저장하는 모양은 같으므로, 지문은 그 모양으로 잰다. */
export function setCanon(fn: Canon | null | undefined): void { canon = (typeof fn === 'function') ? fn : null; }

/** 칸 이름 순으로 다시 담는다 — 서버가 칸 순서를 바꿔 돌려주므로 순서가 지문에 들어가면 안 된다. */
function sortKeys(v: unknown): unknown {
  if (Array.isArray(v)) { return v.map(sortKeys); }
  if (!v || typeof v !== 'object') { return v; }
  const from = v as Record<string, unknown>, o: Record<string, unknown> = {};
  Object.keys(from).sort().forEach(function (k) { o[k] = sortKeys(from[k]); });
  return o;
}

/** 그림에 찍히지 않는 칸. 계산 칸 · 그림 종류 · 검수 메모 기록 · 자재표 줄 옮김 표시 · 시공 체크리스트다. */
const UNSEEN = ['calc', 'part', 'review', 'bom_row', 'checklist'];

/** 시트의 그림 지문. 전달본에 찍히는 것만 보므로, 지문이 같으면 전달본이 지금 그림과 같다.
    폭이 저절로 정해지는 글자의 폭도 뺀다. 그릴 때마다 다시 재는 값이라 컴퓨터마다 1px 다를 수 있고, 그러면 손대지 않은 시트가 고친 것으로 보인다. */
export function sheetSig(sheet: Sheet | null | undefined): string {
  try {
    const src = (canon && sheet) ? canon(sheet) : sheet;
    return digest(JSON.stringify(sortKeys(src || null), function (this: { type?: unknown; autoWidth?: unknown } | null, k: string, v: unknown) {
      if (UNSEEN.indexOf(k) >= 0) { return undefined; }
      if (k === 'w' && this && this.type === 'text' && this.autoWidth !== false) { return undefined; }
      return v;
    }));
  } catch { return ''; }
}

/** 시트들의 그림 지문 { 시트 id: 지문 } — 불러온 직후 한 번 잰다(다시 연 창의 기준). */
export function sheetSigs(sheets: readonly (Sheet | null)[] | null | undefined): Sigs {
  const out: Sigs = {};
  (sheets || []).forEach(function (s) { if (s && s.id) { out[s.id] = sheetSig(s); } });
  return out;
}

/** 다시 연 창이 받은 첫 전달 대기함 목록: 이 창에서 넣지 않은 전달본(ids 중 queued 에 지문 없음)은
    불러온 그대로의 지문(loaded)을 기준으로 적는다 — 그 뒤 고치면 '전달본 예전 것'. 이 창에서 넣은 것은 그대로 둔다.
    ids 는 배열·Set 모두 된다. queued 를 고쳐 돌려준다. */
export function seedQueuedSigs(
  queued: Sigs | null | undefined, loaded: Sigs | null | undefined, ids: { forEach(each: (id: string) => void): void } | null | undefined,
): Sigs {
  const out = queued || {};
  if (!loaded || !ids || typeof ids.forEach !== 'function') { return out; }
  ids.forEach(function (id) {
    const sig = loaded[id];
    if (out[id] == null && sig) { out[id] = sig; }
  });
  return out;
}

/** 지문을 재는 방법의 판 이름. 재는 방법을 바꾸면 올린다. 예전 지문과 섞이면 같은 그림도 고친 것으로 보인다. */
const SIG_VER = 'v2';

/** 서버에 남길 지문. 앞에 판 이름을 붙인다. */
export function tagSig(sig: string): string { return sig ? SIG_VER + ':' + sig : ''; }

/** 시트마다 판 이름을 붙인 지문. 저장할 때 함께 보내면 서버가 전달한 도면과 같은 그림인지 안다. */
export function taggedSigs(sheets: readonly (Sheet | null)[]): Sigs {
  const out = sheetSigs(sheets);
  Object.keys(out).forEach(function (id) { out[id] = tagSig(out[id] ?? ''); });
  return out;
}

/** 전달 대기함 목록의 지문(sig)을 기준으로 적는다 — 다시 연 창도 '넣은 뒤 고쳤나'를 정확히 안다.
    판이 다르거나 없는 항목은 건드리지 않는다(이 창에서 넣을 때와 불러온 때의 지문을 그대로 쓴다). queued 를 고쳐 돌려준다. */
export function applyServerSigs(queued: Sigs | null | undefined, list: readonly ({ sheet_id?: string; sig?: string | null } | null)[] | null | undefined): Sigs {
  const out = queued || {};
  const head = SIG_VER + ':';
  (list || []).forEach(function (it) {
    const s = it && typeof it.sig === 'string' ? it.sig : '';
    if (it && it.sheet_id && s.indexOf(head) === 0 && s.length > head.length) { out[it.sheet_id] = s.slice(head.length); }
  });
  return out;
}

function quoted(name: unknown): string {
  const n = String(name == null ? '' : name).trim() || '도면';
  return "'" + n + "'" + objJosa(n);
}

/** [저장] 알림 — 어느 시트를 넣었는지 이름으로 말한다. */
export function queuedToast(name: unknown): string { return quoted(name) + ' 전달 대기함에 넣었어요'; }

/** 작업 내용 저장은 됐는데 그림(PNG)을 못 넣었을 때. */
export function queueFailToast(name: unknown): string { return '작업 내용은 저장했지만 ' + quoted(name) + ' 전달 대기함에 넣지 못했어요'; }

/** [일괄 저장] 마무리 알림. */
export function allQueuedToast(ok: number, total: number, failNames?: readonly string[] | null): string {
  const fails = (failNames || []).filter(Boolean);
  if (!fails.length) { return '시트 ' + total + '장을 모두 전달 대기함에 넣었어요'; }
  return '시트 ' + total + '장 중 ' + ok + '장을 넣었어요 · 못 넣은 시트: ' + fails.join(', ');
}

/** 가운데 빈 화면 안내(시트 0개). 제품이 없는 주문에서 '좌측에서 제품을 선택'은 할 수 없는 일이라 빈 시트로 이끈다. */
export function emptyCopy(nProducts: number, canSave: boolean): { title: string; sub: string } {
  if (!canSave) {
    return { title: '아직 만든 도면이 없어요', sub: '열람 전용이에요. 도면 담당자·도면팀 또는 관리자만 도면을 만들 수 있어요.' };
  }
  if (!(nProducts > 0)) {
    return { title: '제품이 없는 주문이에요', sub: '아래 [빈 시트 추가]나 위의 [+ 시트]로 빈 시트를 만들어 시작하세요.' };
  }
  return { title: '좌측에서 제품을 선택해 도면을 시작하세요', sub: '제품을 클릭하면 해당 제품의 도면 시트가 자동으로 만들어집니다.' };
}
