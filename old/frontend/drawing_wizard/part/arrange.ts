/** 자동 배치를 시트에 붙일 때 쓰는 것. 자재표 자리 · 놓는 순서 · 사람이 손댔는지 가리기 · 겹친 차례 · 묻는 창과 알림 글. */
import type { Box, Point, SheetObject } from '../core/types';
import { el } from '../el';
import type { Arranged } from './layout';
import { PHOTO_MIN } from './layout-context';
import type { Area } from './pack';
import type { KindCounts, SplitPlan } from './split';

/** 자재표 글자 상자. `line` 은 줄 높이다. */
export interface TextBox extends Box { line: number }

/** 같이 올린 그림의 [묶음 번호, 고른 순서]. */
export type UploadSeq = Record<string, [batch: number, at: number]>;

const PAD = 8;
const TOP_BAND = 200; // 자리표가 머리 바로 아래 이만큼 안에 있으면 자재표 자리는 머리 아래부터

/** 첫 줄이 '[SR]' 처럼 대괄호 머리글로 시작하는 글자(자재표 자리표·자재표). */
export function isBomText(text: string | null | undefined): boolean { return /^\s*\[[^\]\n]{1,12}\]/.test(String(text || '')); }

/** 자재표를 위해 비워 둘 네모. 지금 글자보다 넉넉히 잡아, 자재표를 나중에 쳐도 그림 밑에 숨지 않게 한다. 자재표 글이 없으면 null. */
export function bomZone(rects: TextBox[], area: Area): Box | null {
  if (!rects.length) { return null; }
  let minX = Infinity, minY = Infinity, bottom = -Infinity, line = 0;
  rects.forEach(function (r) {
    minX = Math.min(minX, r.x); minY = Math.min(minY, r.y);
    bottom = Math.max(bottom, r.y + r.h); line = Math.max(line, r.line > 0 ? r.line : 25);
  });
  const x0 = Math.max(area.x0, Math.floor(minX - PAD));
  const y0 = (minY - PAD <= area.y0 + TOP_BAND) ? area.y0 : Math.floor(minY - PAD);
  const y1 = Math.min(area.y1, Math.ceil(Math.max(bottom + 2 * line, minY + 9 * line) + PAD));
  if (x0 >= area.x1 || y1 <= y0) { return null; }
  return { x: x0, y: y0, w: area.x1 - x0, h: y1 - y0 };
}

/** 놓는 순서: images(지금 객체 순서) → { id: 순번 }. seq[id] = [묶음 번호, 고른 순서] 인 그림끼리는
    그 묶음이 차지한 자리 안에서 고른 순서대로 바꿔 앉힌다(안정 정렬). */
export function order(images: { id: string }[], seq: UploadSeq): Record<string, number> {
  const out: Record<string, number> = {}, slots: Record<string, number[]> = {};
  images.forEach(function (o, i) {
    out[o.id] = i;
    const u = seq[o.id];
    if (u) { (slots[u[0]] = slots[u[0]] || []).push(i); }
  });
  Object.values(slots).forEach(function (pos) {
    const picked = pos.map(function (i) { return images[i]!; }).sort(function (a, c) {
      return (seq[a.id]![1] - seq[c.id]![1]) || (out[a.id]! - out[c.id]!);
    });
    picked.forEach(function (o, k) { out[o.id] = pos[k]!; });
  });
  return out;
}

/** 그림 자리 지문 — 배치 뒤 사람이 그림을 옮기거나 지우거나 더했는지 가린다. */
export function signature(objects: SheetObject[] | null | undefined): string {
  return (objects || []).filter(function (o) { return o.type === 'image'; }).map(function (o) {
    return [o.id, o.x, o.y, o.w, o.h, o.rotation || 0, o.flipX ? 1 : 0, o.flipY ? 1 : 0, o.locked ? 1 : 0].join(',');
  }).join(';');
}

/** 놓은 그림은 놓은 순서로 제자리끼리 바꿔 앉히고, 그 그림들보다 아래 깔린 글자는 맨 위로 올린 새 배열. */
export function reorder<T extends { id: string; type: string }>(objects: T[], placedIds: string[]): T[] {
  const rank: Record<string, number> = {}, slots: number[] = [], imgs: T[] = [];
  placedIds.forEach(function (id, i) { rank[id] = i; });
  objects.forEach(function (o, i) { if (rank[o.id] != null) { slots.push(i); imgs.push(o); } });
  imgs.sort(function (a, b) { return rank[a.id]! - rank[b.id]!; });
  const out = objects.slice();
  slots.forEach(function (p, k) { out[p] = imgs[k]!; });
  const last = slots[slots.length - 1] ?? -1;
  const below = function (o: T, i: number): boolean { return o.type === 'text' && i < last; };
  const lifted = out.filter(below);
  return lifted.length ? out.filter(function (o, i) { return !below(o, i); }).concat(lifted) : out;
}

const KIND_WORDS: [keyof KindCounts, string, string][] = [['front', '모듈', '개'], ['iso', '입체 그림', '장'], ['plan', '평면', '장'], ['small', '서랍·부품', '장'],
  ['photo', '사진', '장'], ['other', '미분류', '장']];

/** 옮길 그림 종류 글 — '모듈 1개 · 입체 그림 5장 · 평면 2장'(모듈 = 정면 묶음 수, 나머지는 장수). */
export function kindsText(c: Partial<KindCounts>): string {
  return KIND_WORDS.filter(function ([kind]) { return (c[kind] || 0) > 0; }).map(function ([kind, name, unit]) { return name + ' ' + c[kind] + unit; }).join(' · ');
}

/** '너무 작음' 창 글에 드는 형편. */
export interface CrowdedFacts {
  /** 더 만들 수 있는 시트 수. */
  room: number;
  /** 지킬 치수 글자(px). */
  min?: number;
  /** 돌리거나 잠가 그대로 둘 그림 수. */
  skipped: number;
  /** 글자는 되고 현장 사진만 작아질 때 그 높이(px). */
  photo?: number | null;
  /** 사진 높이 하한(px). */
  photoMin?: number;
}

/** 이 시트에 다 넣으면 무엇이 얼마나 작아지는지. */
function shrinkLine(minText: number | null, photo: number | null | undefined): string {
  if (photo != null) { return '이 시트에 다 넣으면 현장 사진이 높이 ' + Math.max(1, Math.floor(photo)) + 'px 로 작아져요.'; }
  if (minText != null) { return '이 시트에 다 넣으면 치수 글자가 ' + Math.max(1, Math.floor(minText)) + 'px 로 작아져요.'; }
  return '이 시트에 다 넣으면 그림이 아주 작게 놓여요.';
}

/** 시트를 나누면 글자나 사진을 지킬 수 있는지. */
function splitLine(split: SplitPlan, o: CrowdedFacts): string {
  const n = split.sheets.length, min = o.min || 8, photo = o.photo != null;
  if (split.ok) {
    return '시트 ' + n + '장으로 나누면 ' + (photo ? '현장 사진도 높이 ' + (o.photoMin || PHOTO_MIN) + 'px 이상으로'
      : '치수 글자를 모두 ' + min + 'px 이상으로') + ' 놓을 수 있어요.';
  }
  return '시트 ' + n + '장으로 나눠도 일부 그림은 ' + (photo ? '작게 놓여요' : '글자가 ' + min + 'px 보다 작아요') +
    (n > o.room ? ' — 시트는 10장까지예요.' : '.');
}

/** 새 시트로 옮길 그림을 종류마다 더한다. 첫 줄은 지금 시트라 뺀다. */
function movedCounts(split: SplitPlan): Partial<KindCounts> & { n: number } {
  const moved: Partial<KindCounts> & { n: number } = { n: 0 };
  split.counts.slice(1).forEach(function (c) {
    (Object.keys(c) as (keyof KindCounts)[]).forEach(function (k) { moved[k] = (moved[k] || 0) + c[k]; });
  });
  return moved;
}

/** '너무 작음' 창 글. minText 는 가장 작은 치수 글자(px), split 은 나누기 셈이고 나눌 수 없으면 null 이다. */
export function crowdedLines(minText: number | null, split: SplitPlan | null, o: CrowdedFacts): string[] {
  const stay = o.skipped > 0 ? ['돌리거나 잠근 그림 ' + o.skipped + '장은 그대로 둬요.'] : [];
  const lines = [shrinkLine(minText, o.photo)];
  if (!split || split.sheets.length < 2) {
    lines.push(o.room > 0 ? '한 묶음만으로도 글자가 작아지는 큰 그림이에요 — [그래도 이 시트에]로 놓아 주세요.'
      : '시트가 10장이라 더 나눌 수 없어요 — [그래도 이 시트에]로 작게 놓거나 시트를 정리해 주세요.');
    return lines.concat(stay);
  }
  const moved = movedCounts(split);
  lines.push(splitLine(split, o));
  lines.push('이 시트에 ' + split.counts[0]!.n + '장을 두고 새 시트 ' + (split.sheets.length - 1) + '장에 ' + moved.n + '장을 옮겨요 — ' +
    kindsText(moved) + '.');
  return lines.concat(stay, '나누면 시트마다 다시 배치해요. 이 시트에서 Ctrl+Z 한 번이면 새 시트와 옮긴 그림까지 처음대로 돌아와요.');
}

/** '그래도 이 시트에' 로 놓은 뒤 알림 — 글자를 못 지켰으면 가장 작은 글자, 글자는 되고 사진만 작으면 사진 높이. */
export function keptText(r: Pick<Arranged, 'crowded' | 'minText' | 'why' | 'photo'>): string {
  const tail = ' (되돌리기 Ctrl+Z)';
  if (!r.crowded) { return '종류에 맞춰 배치했습니다' + tail; }
  if (r.why === 'photo' && r.photo != null) { return '현장 사진을 작게 놓았어요 — 높이 ' + r.photo + 'px' + tail; }
  return '그림을 작게 놓았어요' + (r.minText != null ? ' — 가장 작은 글자 ' + Math.max(1, Math.floor(r.minText)) + 'px' : '') + tail;
}

/** 새 시트에 깔 자리표가 차지할 글자 상자를 어림한다. 아직 그리지 않아 잴 수 없다. */
export function seedRects(objs: (Point & { text?: string })[], size: number): TextBox[] {
  const line = (size > 0 ? size : 20) * 1.25;
  return objs.map(function (o) {
    const rows = String(o.text || '').split('\n');
    const w = Math.max.apply(null, rows.map(function (r) { return r.length; }));
    return { x: o.x, y: o.y, w: Math.ceil(w * line * 0.75), h: Math.round(rows.length * line), line: line };
  });
}

/** 배치에서 뺀 그림 안내 — n = 돌리거나 잠가서 그대로 둔 그림 수, out = 그중 테두리 밖에 있는 수(골라 둔다). */
export function skippedNote(n: number, out: number): string {
  if (!(n > 0)) { return ''; }
  return ' · 돌리거나 잠근 그림 ' + n + '장은 그대로 두었어요' + (out > 0 ? ' — 테두리 밖 ' + out + '장을 골라 두었어요' : '');
}

const GUESS_KEYS: Record<string, [name: string, key: number]> = { '정면·내부': ['내부', 1], '정면·도어': ['도어', 2], '입체·내부': ['입체 내부', 3], '입체·도어': ['입체 도어', 4] };

/** 부품·서랍으로 짐작했지만 크기가 같아 짝 자리에 놓은 그림안내 — 맞으면 숫자키로 굳히게 이끈다.
    guesses = [짝 이름표, …](사람이 정한 그림은 뺀 것). */
export function guessNote(g: string[]): string {
  const k = GUESS_KEYS[g[0] || ''];
  if (!k) { return ''; }
  const same = g.every(function (x) { return x === g[0]; });
  return ' · 크기가 같아 ' + (same ? k[0] : '짝') + ' 자리에 놓은 그림 ' + g.length + '장 — ' +
    (same ? '맞으면 골라서 숫자키 ' + k[1] : '종류를 확인해 주세요');
}

export interface Choice<Id> { id: Id; label: string; primary?: boolean }

export interface Question<Id> {
  title: string;
  lines: string[];
  /** 덜 중요한 것부터. 세로로 쌓을 때는 거꾸로 놓는다. */
  buttons: Choice<Id>[];
}

/** 단추를 주 단추부터 만든다. 읽는 순서와 Tab 순서도 같다. */
function choiceButtons<Id>(choices: Choice<Id>[], finish: (id: Id) => void): HTMLButtonElement[] {
  const list = choices.slice().reverse();
  return list.filter(function (b) { return b.primary; }).concat(list.filter(function (b) { return !b.primary; })).map(function (b) {
    const btn = el('button', 'dws-btn' + (b.primary ? ' dws-btn-primary' : ''), b.label);
    btn.type = 'button';
    btn.addEventListener('click', function () { finish(b.id); });
    return btn;
  });
}

function openDialog(dlg: HTMLDialogElement): void {
  (document.getElementById('dws-root') || document.body).appendChild(dlg);
  if (dlg.showModal) {
    try { dlg.showModal(); } catch { dlg.setAttribute('open', ''); }
  } else { dlg.setAttribute('open', ''); }
}

/** 화면 안에 묻는 창을 띄우고 고른 단추의 id 를 준다. 닫거나 Esc 를 누르면 null. 떠 있는 동안 마법사 단축키는 막는다. */
export function ask<Id extends string | null>(o: Question<Id>): Promise<Id | null> {
  return new Promise(function (resolve) {
    const dlg = el('dialog', 'dws-dialog dws-arrange-dialog dws-ui');
    const body = el('div', 'dws-dialog-body'), actions = el('div', 'dws-dialog-actions');
    const title = el('h2', 'dws-dialog-title', o.title);
    title.id = 'dws-arrange-title';
    dlg.setAttribute('aria-labelledby', title.id);
    let done = false;
    function finish(v: Id | null): void {
      if (done) { return; }
      done = true;
      try { if (dlg.close) { dlg.close(); } } catch { /* 이미 닫힘 */ }
      dlg.remove();
      resolve(v);
    }
    const buttons = choiceButtons(o.buttons, finish);
    actions.append(...buttons);
    body.append(title, ...o.lines.map(function (t, i) { return el('p', i ? 'dws-arrange-sub' : 'dws-arrange-msg', t); }), actions);
    dlg.appendChild(body);
    dlg.addEventListener('cancel', function (e) { e.preventDefault(); finish(null); });
    dlg.addEventListener('keydown', function (e) { e.stopPropagation(); });   // 뒤의 Ctrl+Z·Delete 가 돌지 않게
    openDialog(dlg);
    buttons[0]?.focus();   // 주 단추가 있으면 그것이 맨 앞이다
  });
}
