/**
 * 왼쪽 칸의 특이 사항 · 강조 문구 카드. 그 글자를 시트에 넣고 고치고 지운다.
 * - 특이 사항은 빨간 굵은 글자다. id 가 'n-' 로 시작하면 실선 상자(제작), 'nc-' 면 점선 상자(현장 · 고객)다. 강조 문구는 'st-' 이고
 *   오른쪽 위 빨간 테두리다. 예전 화면에서 열어도 빨간 글자로 보인다.
 * - 저절로 놓기로 정리한 시트면 고칠 때마다 칸을 다시 놓는다. 아니면 왼쪽 위에 놓고 사람이 옮긴다.
 * - 직접 쓴 강조 문구는 단추로 남는다. 이 컴퓨터에만 남고, 쓰는 칸은 늘 비워 둔다. 지금 문구를 넣어 두면 단추처럼 보여 쓰는 칸을 못 찾는다.
 */
import type { Sheet, TextObject } from '../core/types';
import { el } from '../el';
import { button, onEnter, type ReadyView } from './parts';
import { noteKind, role } from './slots';
import type { V2Api } from './types';

const RED = '#d2232a';
const NOTE_SIZE = 17;
const STAMP_SIZE = 24;
const MAX = 80;
const QUICK = ['비규격', '원도어', '현장 확인'];
const MINE_KEY = 'foms.dws.v2.stamps';
const MINE_MAX = 8;
const STAMP_MAX = 24;

/** 띄어쓰기를 한 칸으로 줄이고 길이를 자른다. */
function tidy(text: unknown, max: number): string { return String(text || '').replace(/\s+/g, ' ').trim().slice(0, max); }

function find(sheet: Sheet, id: string): TextObject | null {
  return sheet.objects.find(function (o): o is TextObject { return o.id === id && o.type === 'text'; }) ?? null;
}

/** 고친 뒤 칸을 다시 놓거나 다시 그린다. */
function after(api: V2Api, sheet: Sheet): void {
  api.core.markDirty();
  if (api.mode() === 'auto' && sheet.form.v2_layout) { api.arrange('note', {}); return; }
  api.core.redraw();
  api.refresh();
}

function put(api: V2Api, sheet: Sheet, prefix: string, text: string, size: number): void {
  sheet.objects.push(api.core.normalize({ id: api.core.rid(prefix), type: 'text', x: 70, y: 70, w: 1, text: text, size: size,
    color: RED, bold: true, align: 'left', rotation: 0 }));
}

/** 글을 바꾼다. 비우면 지운다. 폭은 그릴 때 다시 잰다. */
function rewrite(sheet: Sheet, o: TextObject, text: string): void {
  if (!text) { sheet.objects = sheet.objects.filter(function (x) { return x !== o; }); return; }
  o.text = text;
  o.w = 1;
}

export function add(api: V2Api, text: string, kind: 'make' | 'site'): void {
  const sh = api.core.sheet(), t = tidy(text, MAX);
  if (!sh || !t || !api.core.canSave()) { return; }
  api.core.recordUndo();
  put(api, sh, kind === 'site' ? 'nc-' : 'n-', t, NOTE_SIZE);
  after(api, sh);
}

function edit(api: V2Api, id: string, text: string): void {
  const sh = api.core.sheet(), o = sh && find(sh, id), t = tidy(text, MAX);
  if (!o || o.runs || !api.core.canSave() || t === o.text) { return; }
  api.core.recordUndo();
  rewrite(sh, o, t);
  after(api, sh);
}

/** 실선과 점선을 바꾼다. */
function toggle(api: V2Api, id: string): void {
  const sh = api.core.sheet(), o = sh && find(sh, id);
  if (!o || !api.core.canSave()) { return; }
  api.core.recordUndo();
  o.id = api.core.rid(noteKind(o) === 'site' ? 'n-' : 'nc-');
  after(api, sh);
}

function remove(api: V2Api, id: string): void {
  const sh = api.core.sheet();
  if (!sh || !find(sh, id) || !api.core.canSave()) { return; }
  api.core.recordUndo();
  sh.objects = sh.objects.filter(function (x) { return x.id !== id; });
  after(api, sh);
}

/** 이 컴퓨터에 남긴 내 문구. 읽지 못하면 없는 것으로 본다. */
export function mine(): string[] {
  try {
    const list: unknown = JSON.parse(window.localStorage.getItem(MINE_KEY) || '[]');
    return Array.isArray(list) ? list.map(function (t) { return tidy(t, STAMP_MAX); })
      .filter(function (t, i, a) { return t && a.indexOf(t) === i; }).slice(0, MINE_MAX) : [];
  } catch { return []; }
}

function saveMine(list: string[]): void {
  try { window.localStorage.setItem(MINE_KEY, JSON.stringify(list.slice(0, MINE_MAX))); } catch { /* 저장이 막힌 브라우저에서는 단추로 남기지 않는다 */ }
}

export function remember(text: string): void {
  const t = tidy(text, STAMP_MAX), list = mine();
  if (t && QUICK.indexOf(t) < 0 && list.indexOf(t) < 0) { saveMine([t].concat(list)); }
}

export function forget(text: string): void { saveMine(mine().filter(function (x) { return x !== text; })); }

/** 강조 문구를 바꾼다. 비우면 지운다. */
export function setStamp(api: V2Api, text: string): void {
  const sh = api.core.sheet(), t = tidy(text, STAMP_MAX);
  if (!sh || !api.core.canSave()) { return; }
  const o = sh.objects.find(function (x): x is TextObject { return role(x) === 'stamp'; });
  if (o ? t === o.text : !t) { return; }
  api.core.recordUndo();
  if (o) { rewrite(sh, o, t); } else { put(api, sh, 'st-', t, STAMP_SIZE); }
  after(api, sh);
}

function textInput(cls: string, max: number): HTMLInputElement {
  const input = el('input', cls);
  input.type = 'text';
  input.maxLength = max;
  return input;
}

function noteRow(o: TextObject, api: V2Api, editable: boolean): HTMLElement {
  const box = el('div', 'dws-v2-note-row'), site = noteKind(o) === 'site', input = textInput('dws-v2-note-input', MAX);
  input.value = o.text || '';
  input.disabled = !editable || !!o.runs;
  input.setAttribute('aria-label', '특이 사항');
  onEnter(input, function () { input.blur(); });
  input.addEventListener('change', function () { edit(api, o.id, input.value); });
  box.appendChild(input);
  if (editable) {
    const k = button(site ? '점선' : '실선', 'dws-v2-note-kind' + (site ? ' dws-v2-note-kind-site' : ''), function () { toggle(api, o.id); });
    k.title = site ? '점선 = 현장 · 고객 몫 (누르면 실선)' : '실선 = 제작 몫 (누르면 점선)';
    box.appendChild(k);
    box.appendChild(button('×', 'dws-v2-note-del', function () { remove(api, o.id); }, '특이 사항 지우기'));
  }
  return box;
}

function addRow(api: V2Api): HTMLElement {
  const box = el('div', 'dws-v2-note-row dws-v2-note-add'), input = textInput('dws-v2-note-input', MAX);
  function submit(): void { add(api, input.value, 'make'); }
  input.placeholder = '특이 사항 더하기 (예: 좌벽 스라 맞춤)';
  input.setAttribute('aria-label', '특이 사항 더하기');
  onEnter(input, submit);
  box.appendChild(input);
  box.appendChild(button('더하기', 'dws-v2-note-addbtn', submit));
  return box;
}

export function card(view: ReadyView, api: V2Api): HTMLElement {
  const g = view.plan.g, editable = api.core.canSave(), c = el('div', 'dws-v2-card dws-v2-card-notes'), h = el('div', 'dws-v2-card-head');
  c.setAttribute('data-slot', 'notes');
  h.appendChild(el('span', 'dws-v2-card-badge dws-v2-card-badge-word', '특이'));
  h.appendChild(el('span', 'dws-v2-card-title', '특이 사항 ' + g.notes.length));
  c.appendChild(h);
  g.notes.forEach(function (o) { c.appendChild(noteRow(o, api, editable)); });
  if (editable) { c.appendChild(addRow(api)); }
  c.appendChild(stampRow(g.stamp, api, editable));
  return c;
}

/** 강조 문구 줄. 지금 문구, 기본 단추와 내 단추, 직접 쓰는 칸이 있다. */
function stampRow(st: TextObject | null, api: V2Api, editable: boolean): HTMLElement {
  const box = el('div', 'dws-v2-stamp-row');
  function quick(text: string): HTMLButtonElement { return button(text, 'dws-v2-stamp-quick', function () { setStamp(api, text); }); }
  box.appendChild(el('span', 'dws-v2-stamp-label', '강조 문구 (오른쪽 위 빨간 상자)' + (st ? ': ' + st.text : ' — 없음')));
  if (!editable) { return box; }
  QUICK.forEach(function (q) { box.appendChild(quick(q)); });
  mine().forEach(function (q) {
    const chip = el('span', 'dws-v2-stamp-mine');
    chip.appendChild(quick(q));
    chip.appendChild(button('×', 'dws-v2-stamp-forget', function () { forget(q); api.refresh(); }, '내 문구 단추 지우기: ' + q));
    box.appendChild(chip);
  });
  if (st) { box.appendChild(button('빼기', 'dws-v2-stamp-quick', function () { setStamp(api, ''); })); }
  box.appendChild(stampInput(api));
  return box;
}

/** 강조 문구를 직접 쓰는 칸. 넣으면 내 단추로도 남는다. */
function stampInput(api: V2Api): HTMLElement {
  const box = el('div', 'dws-v2-stamp-add'), input = textInput('dws-v2-note-input dws-v2-stamp-input', STAMP_MAX);
  function submit(): void {
    const t = tidy(input.value, STAMP_MAX);
    if (!t) { return; }
    remember(t);
    setStamp(api, t);
    api.refresh();   // 문구가 그대로면 다시 배치하지 않는다. 그래도 새 단추는 보여야 한다
  }
  input.placeholder = '내 문구 쓰기 (예: 상판 별도)';
  input.setAttribute('aria-label', '강조 문구 직접 쓰기 — 넣으면 단추로 남아요');
  onEnter(input, submit);
  box.appendChild(input);
  box.appendChild(button('넣기', 'dws-v2-note-addbtn', submit));
  return box;
}
