/**
 * 오른쪽에 여닫는 자재표 계산 칸. 치수와 모듈을 넣으면 자재표 줄을 셈해 보이고, 시트에 사람이 친 자재표와 줄마다 맞춰 본다.
 * 시트에 넣거나 복사하게 하지는 않는다. 사람이 따로 친 것과 맞춰 본 기록이 규칙을 다듬는 자료이기 때문이다.
 * 열어 보기만 해서는 시트가 바뀌지 않고, 값을 처음 고칠 때 시트에 계산이 붙는다.
 */
import type { CalcInputs, Product, Sheet, SheetCalc } from '../core/types';
import { el } from '../el';
import { calc, emptyInputs, toText } from './calc';
import { parseBom, type BomRows } from './compare';
import * as form from './form';
import { renderTop, renderWhy } from './results';
import { labelName, load as loadRules, type BomRulesInfo, type SayToast } from './rules';
import { open as openRules } from './rules-dialog';

/** 마법사가 켤 때 건네는 것. `onChange` 는 시트를 고쳤을 때, `onOpenChange` 는 칸을 여닫은 뒤에 불린다. */
export interface PanelOptions {
  host: HTMLElement;
  button?: HTMLElement | null;
  getSheet(): Sheet | null | undefined;
  getProduct(sheet: Sheet): Product | null;
  canSave(): boolean;
  onChange(): void;
  toast: SayToast;
  onOpenChange?(open: boolean): void;
}

/** `why` 와 `rulesBtn` 은 칸을 다시 그릴 때마다 새로 생긴다. */
interface PanelParts { top: HTMLElement; body: HTMLElement; grip: HTMLElement; why: HTMLElement | null; rulesBtn: HTMLButtonElement | null }

const NOTE = '참고용 계산입니다. 자재표는 지금처럼 시트에 직접 쳐 주세요. 둘을 맞춰 본 기록으로 계산 규칙을 다듬고, ' +
  '도면팀이 규칙을 확인하면 시트에 넣는 단추를 엽니다.';
const WIDTH_KEY = 'dws-calc-width';
const W_MIN = 280;
const W_MAX = 420;
const W_DEF = 340;
let ctx: PanelOptions | null = null;
let info: BomRulesInfo | null = null;
let loading: Promise<void> | null = null;
let isOpen = false;
let els!: PanelParts;
let inp: CalcInputs | null = null;
let lastSheetId: string | null = null;
let lastCalc: SheetCalc | undefined;

function editable(): boolean { return !!(ctx && ctx.canSave()); }

/** 값 하나를 고친다. 처음이면 시트에 계산을 붙이고, 다시 셈하고, 저장할 것이 생겼다고 알린다. */
const edit: form.EditInput = function (key, value) {
  const s = ctx && ctx.getSheet();
  if (!ctx || !s || !inp || !editable()) { return; }
  inp[key] = value;
  if (!s.calc || s.calc.in !== inp) { s.calc = { in: inp, mode: 'shadow' }; }
  lastCalc = s.calc;
  refresh();
  ctx.onChange();
};

/** 시트의 글 상자에서 [SR] · [DOOR] 같은 머리글 아래 줄을 읽는다. */
function sheetRows(s: Sheet): BomRows {
  return parseBom((s.objects || []).map(function (o) { return o.type === 'text' ? o.text : ''; }));
}

/** 위의 결과가 길어지면 아래 구역이 줄어 치던 칸이 가려질 수 있다. 치는 칸을 보이는 곳에 둔다. */
function keepFocusVisible(): void {
  const ae = document.activeElement;
  if (ae && ae !== els.body && els.body.contains(ae)) { ae.scrollIntoView({ block: 'nearest' }); }
}

/** 다시 셈한다. 시트에 계산이 붙어 있으면 계산한 글과 규칙의 판도 새로 적어 저장할 때 같이 나가게 한다. */
function refresh(): void {
  const s = ctx && ctx.getSheet();
  if (!s || !info || !inp || !els.why) { return; }
  const lines = calc(inp, info.rules);
  if (s.calc && s.calc.in === inp) { s.calc.out = toText(lines); s.calc.rules = info.label; }
  renderTop(els.top, lines, sheetRows(s));
  renderWhy(els.why, lines);
  form.refresh();
  keepFocusVisible();
}

/** 쓰고 있는 규칙과 [규칙 고치기] 단추. 고칠 수 없는 사람에게는 [규칙 보기]다. */
function renderRulesRow(opts: PanelOptions, used: BomRulesInfo): void {
  const row = els.body.appendChild(el('div', 'dws-calc-rules-row'));
  row.appendChild(el('span', 'dws-calc-rules-text', (labelName(used.label) || '계산 규칙') + ' 사용 중'));
  const btn = els.rulesBtn = row.appendChild(el('button', 'dws-btn dws-calc-small', used.can_edit ? '규칙 고치기' : '규칙 보기'));
  btn.type = 'button';
  btn.title = used.can_edit ? '고친 숫자는 도면팀 전체 계산에 바로 적용됩니다' : '규칙은 도면팀·관리자만 고칠 수 있습니다';
  btn.addEventListener('click', function () {
    openRules(used, function (next) { info = next; render(); }, opts.toast, function () { if (els.rulesBtn) { els.rulesBtn.focus(); } });
  });
}

function message(text: string): void {
  els.top.hidden = true;
  els.body.appendChild(el('p', 'dws-calc-empty', text));
}

/** 칸을 통째로 새로 그린다. */
function render(): void {
  if (!ctx) { return; }
  const s = ctx.getSheet();
  els.body.textContent = '';
  els.why = null;
  els.rulesBtn = null;
  lastSheetId = s ? s.id : null;
  lastCalc = s ? s.calc : undefined;
  if (!info) { message(loading ? '계산 규칙을 불러오는 중입니다…' : '계산 규칙을 불러오지 못했습니다. 칸을 닫았다가 다시 열어 주세요.'); return; }
  if (!s) { message('왼쪽에서 제품을 골라 시트를 먼저 여세요.'); return; }
  renderSheet(ctx, s, info);
}

function renderSheet(opts: PanelOptions, s: Sheet, used: BomRulesInfo): void {
  const product = opts.getProduct(s);
  inp = (s.calc && s.calc.in) ? s.calc.in : emptyInputs(used.rules, product);
  if (!Array.isArray(inp.mods)) { inp.mods = []; }
  els.top.hidden = false;
  form.build(els.body, { inp: inp, rules: used.rules, product: product, editable: editable(), edit: edit, render: render, sheetId: s.id });
  const why = form.fold(els.body, 'why');
  why.label.textContent = '계산식 보기';
  els.why = why.body;
  renderRulesRow(opts, used);
  refresh();
}

/** 칸 폭을 바꾼다. `keep` 이면 이 브라우저에 기억해 둔다. */
function setWidth(host: HTMLElement, w: number, keep: boolean): number {
  w = Math.max(W_MIN, Math.min(W_MAX, Math.round(w) || W_DEF));
  host.style.setProperty('--dws-calc-w', w + 'px');
  els.grip.setAttribute('aria-valuenow', String(w));
  if (keep) { try { window.localStorage.setItem(WIDTH_KEY, String(w)); } catch (_) { /* 기억 못 해도 이번 폭은 쓴다 */ } }
  return w;
}

/** 칸 왼쪽 가장자리 손잡이 — 끌거나 ←/→ 키로 폭을 바꾼다. */
function initGrip(host: HTMLElement): void {
  const grip = els.grip;
  host.appendChild(grip);
  grip.tabIndex = 0;
  grip.title = '끌어서 칸 폭 바꾸기(280~420)';
  grip.setAttribute('role', 'separator');
  grip.setAttribute('aria-orientation', 'vertical');
  grip.setAttribute('aria-label', '계산 칸 폭');
  grip.setAttribute('aria-valuemin', String(W_MIN));
  grip.setAttribute('aria-valuemax', String(W_MAX));
  let saved = W_DEF;
  try { saved = Number(window.localStorage.getItem(WIDTH_KEY)) || W_DEF; } catch (_) { saved = W_DEF; }
  let cur = setWidth(host, saved, false), startX = 0, startW = cur, drag = false;
  grip.addEventListener('pointerdown', function (e) {
    drag = true; startX = e.clientX; startW = cur;
    if (grip.setPointerCapture) { try { grip.setPointerCapture(e.pointerId); } catch (_) { /* 잡지 못해도 끌기는 된다 */ } }
    e.preventDefault();
  });
  grip.addEventListener('pointermove', function (e) { if (drag) { cur = setWidth(host, startW + (startX - e.clientX), false); } });
  function end(): void { if (drag) { drag = false; cur = setWidth(host, cur, true); } }
  grip.addEventListener('pointerup', end);
  grip.addEventListener('pointercancel', end);
  grip.addEventListener('keydown', function (e) {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') { return; }
    e.preventDefault();
    e.stopPropagation();   // 뒤 캔버스의 '고른 그림 1px 옮기기'로 새지 않게
    cur = setWidth(host, cur + (e.key === 'ArrowLeft' ? 10 : -10), true);
  });
}

/** 칸을 여닫는다. 규칙의 숫자는 처음 열 때 받는다. */
function setOpen(on: boolean): void {
  if (!ctx || on === isOpen) { return; }
  isOpen = on;
  ctx.host.hidden = !on;
  if (ctx.button) { ctx.button.setAttribute('aria-expanded', String(on)); ctx.button.classList.toggle('dws-btn-on', on); }
  if (on) {
    if (!info && !loading) {
      loading = loadRules().then(function (d) { info = d; loading = null; if (isOpen) { render(); } });
    }
    render();
  }
  if (ctx.onOpenChange) { ctx.onOpenChange(on); }   // 칸이 보인 뒤에 불러야 마법사가 남은 폭을 잴 수 있다
}

export function toggle(): void { setOpen(!isOpen); }

const FOLD_BELOW = 0.8;

/** 칸을 연 뒤의 화면. `avail` 은 좌우 여백을 뺀 캔버스 폭이다. */
export interface RoomNow { zoom: number; avail: number; stageW: number; productsOpen: boolean }

/**
 * 칸을 연 뒤 시트를 다 보이게 하려면 무엇을 할지 정한다. 시트가 칸에 가리지 않으면 null 이다.
 * `zoom` 은 폭에 맞춘 배율이고, 그것이 80% 아래로 떨어지면 글자가 너무 작아져 왼쪽 제품 목록도 접으라고(`fold`) 한다.
 */
export function roomPlan(o: RoomNow | null): { zoom: number; fold: boolean } | null {
  if (!o || !(o.avail > 0) || !(o.stageW > 0) || o.stageW * o.zoom <= o.avail + 1) { return null; }
  const fit = Math.min(1, o.avail / o.stageW);
  return { zoom: fit, fold: !!o.productsOpen && fit < FOLD_BELOW };
}

/** 마법사가 시트를 다시 그릴 때마다 부른다. 시트나 그 계산이 바뀌었으면 새로 그리고, 아니면 다시 맞춰 보기만 한다. */
export function sync(): void {
  if (!isOpen || !ctx) { return; }
  const s = ctx.getSheet();
  if (!s || s.id !== lastSheetId || s.calc !== lastCalc) { render(); return; }
  refresh();
}

/** 칸의 제목 줄과, ⓘ 를 누르면 펴지는 안내 글. */
function renderHead(host: HTMLElement): void {
  const head = host.appendChild(el('div', 'dws-calc-head'));
  head.appendChild(el('span', 'dws-calc-title', '자재표 계산'));
  const about = head.appendChild(el('button', 'dws-calc-info', 'ⓘ'));
  about.type = 'button';
  about.title = '이 칸은 무엇을 하나요?';
  about.setAttribute('aria-label', '자재표 계산 안내');
  about.setAttribute('aria-expanded', 'false');
  about.setAttribute('aria-controls', 'dws-calc-note');
  const badge = head.appendChild(el('span', 'dws-calc-badge', '참고용'));
  badge.title = '계산만 보여 주고 시트에는 넣지 않습니다';
  const close = head.appendChild(el('button', 'dws-calc-close', '✕'));
  close.type = 'button';
  close.title = '닫기';
  close.setAttribute('aria-label', '자재표 계산 닫기');
  close.addEventListener('click', function () { setOpen(false); });
  const note = host.appendChild(el('p', 'dws-calc-note', NOTE));
  note.id = 'dws-calc-note';
  note.hidden = true;
  about.addEventListener('click', function () {
    note.hidden = !note.hidden;
    about.setAttribute('aria-expanded', String(!note.hidden));
  });
}

/** 칸의 틀을 그리고 앱바 단추를 잇는다. 문서마다 한 번만 부른다. */
export function init(opts: PanelOptions): boolean {
  ctx = opts;
  const host = opts.host;
  renderHead(host);
  els = { top: host.appendChild(el('div', 'dws-calc-top')), body: host.appendChild(el('div', 'dws-calc-body')), grip: el('div', 'dws-calc-grip'), why: null, rulesBtn: null };
  els.top.hidden = true;
  initGrip(host);
  if (opts.button) { opts.button.addEventListener('click', toggle); }
  return true;
}
