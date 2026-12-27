/**
 * 계산 칸에서 값을 넣는 곳. 모듈 묶음과 제품 · 치수 묶음을 그리고, 접고 펴는 틀을 함께 쓰게 내놓는다.
 * 제품 · 치수는 폭 · 깊이 · 높이가 차 있으면 한 줄로 접어 둔다. 치는 도중에는 접지 않는다.
 */
import type { CalcInputs, CalcModule, Product } from '../core/types';
import { el } from '../el';
import { LINES, LINE_NAMES, parseSpec } from './calc';
import type { BomRules } from './rules';

export type EditInput = <K extends keyof CalcInputs>(key: K, value: CalcInputs[K]) => void;

/** 계산 칸이 건네는 것. `edit` 는 고친 칸을 시트에 적고, `render` 는 칸을 통째로 다시 그린다. */
export interface FormContext {
  inp: CalcInputs;
  rules: BomRules;
  product: Product | null;
  editable: boolean;
  edit: EditInput;
  render(): void;
  sheetId: string;
}

/** 접는 묶음. `onToggle` 은 사람이 접거나 편 뒤에 불린다. */
export interface Fold { body: HTMLElement; label: HTMLElement; onToggle: ((on: boolean) => void) | null; isOpen(): boolean }

/** 값이 바뀔 때마다 고칠 자리. */
interface Refs {
  modsLabel: HTMLElement;
  rest: HTMLElement;
  split: HTMLButtonElement;
  /** 옆벽 SR 왼쪽 · 오른쪽에 나눠 넣을 폭. 권하지 않을 때는 없다. */
  half: [number, number] | null;
  basics: Fold;
  nomold: HTMLElement;
}

const HANDLE_NAMES = { phoenix: '피닉스바', other: '그 밖(푸쉬 등)' };
const NOMOLD_NAMES = { ceiling: '천장까지(천장 − 45)', std: '표준 문(2160 등)' };
/** [칸, 이름, 고를 수 있는 수]. 고를 수가 없으면 숫자를 친다. */
const MOD_COLS: [keyof CalcModule, string, number[]?][] = [['w', '폭'], ['doors', '문 짝', [0, 1, 2]], ['drawers', '서랍', [0, 1, 2, 3, 4]], ['rods', '옷봉', [0, 1, 2]]];
const MAX_MODS = 24; // 서버가 받는 모듈 수. calc.ts 의 MAX_MODS 와 같다
const SPLIT_MAX = 600; // 남는 폭이 이보다 크면 모듈을 덜 넣은 것으로 보고 옆벽 SR 나눔을 권하지 않는다
const opened: Record<string, boolean> = { mods: true }; // 사람이 접고 편 상태(다시 그려도 그대로)
let basicsFor: { id: string; open: boolean } | null = null; // '제품·치수' 묶음을 사람이 접고 편 시트
let f!: FormContext;
let refs: Partial<Refs> = {};
let focusNew = false;

function intOf(v: string): number { const n = Math.round(Number(v)); return isFinite(n) && n > 0 ? n : 0; }

function button(cls: string, text?: string): HTMLButtonElement { const b = el('button', cls, text); b.type = 'button'; return b; }

/** 접는 묶음 하나를 그린다. `open` 을 주지 않으면 사람이 마지막에 둔 대로다. `extra` 는 제목 옆에 붙일 단추다. */
export function fold(host: HTMLElement, key: string, open?: boolean, extra?: HTMLElement | null): Fold {
  const box = host.appendChild(el('section', 'dws-calc-fold'));
  const head = box.appendChild(el('div', 'dws-calc-fold-head'));
  const btn = head.appendChild(button('dws-calc-fold-btn'));
  const mark = btn.appendChild(el('span', 'dws-calc-fold-mark'));
  const label = btn.appendChild(el('span', 'dws-calc-fold-label'));
  if (extra) { head.appendChild(extra); }
  const body = box.appendChild(el('div', 'dws-calc-fold-body'));
  body.id = 'dws-calc-fold-' + key;
  btn.setAttribute('aria-controls', body.id);
  const api: Fold = { body: body, label: label, onToggle: null, isOpen: function () { return !body.hidden; } };
  function set(on: boolean): void {
    body.hidden = !on;
    mark.textContent = on ? '▾' : '▸';
    btn.setAttribute('aria-expanded', String(on));
  }
  btn.addEventListener('click', function () {
    set(!!body.hidden);
    opened[key] = !body.hidden;
    if (api.onToggle) { api.onToggle(!body.hidden); }
  });
  set(open == null ? !!opened[key] : open);
  return api;
}

/* ---- 제품·치수 ---- */
function choice(host: HTMLElement, label: string, value: string, names: Record<string, string>, pick: (value: string) => void): HTMLElement {
  const wrap = host.appendChild(el('label', 'dws-calc-field'));
  wrap.appendChild(el('span', 'dws-calc-field-name', label));
  const sel = wrap.appendChild(el('select'));
  Object.keys(names).forEach(function (k) { const o = el('option', '', names[k]); o.value = k; sel.appendChild(o); });
  sel.value = value;
  sel.disabled = !f.editable;
  sel.addEventListener('change', function () { pick(sel.value); syncNomold(); });
  return wrap;
}

function numBox(value: number): HTMLInputElement {
  const box = el('input');
  box.type = 'number'; box.min = '0'; box.step = '1'; box.inputMode = 'numeric';
  box.value = value > 0 ? String(value) : '';
  box.disabled = !f.editable;
  return box;
}

function number(host: HTMLElement, label: string, key: 'W' | 'D' | 'H' | 'zone' | 'door_h' | 'sr_l' | 'sr_r', hint: string): void {
  const wrap = host.appendChild(el('label', 'dws-calc-field'));
  wrap.appendChild(el('span', 'dws-calc-field-name', label));
  const box = wrap.appendChild(numBox(f.inp[key]));
  box.placeholder = hint;
  box.addEventListener('input', function () { f.edit(key, intOf(box.value)); });
}

/** 무몰딩 문 높이는 무몰딩 제품일 때만 보인다. */
function syncNomold(): void { if (refs.nomold) { refs.nomold.hidden = f.inp.line !== 'nomold'; } }

function filled(inp: CalcInputs): boolean { return inp.W > 0 && inp.D > 0 && inp.H > 0; }

function basicsText(inp: CalcInputs): string {
  const t = [LINE_NAMES[inp.line] || '', HANDLE_NAMES[inp.handle] || '',
    [inp.W, inp.D, inp.H].map(function (v) { return v > 0 ? v : '—'; }).join('×')];
  if (inp.ep > 0) { t.push('EP ' + inp.ep); }
  if (inp.sr_l > 0 || inp.sr_r > 0) { t.push('옆벽 SR ' + inp.sr_l + '·' + inp.sr_r); }
  if (inp.door_h > 0) { t.push('문 높이 ' + inp.door_h); }
  return t.join(' · ');
}

function renderBasics(host: HTMLElement): void {
  const grid = host.appendChild(el('div', 'dws-calc-grid'));
  const lines: Record<string, string> = {};
  LINES.forEach(function (k) { lines[k] = LINE_NAMES[k]; });
  choice(grid, '제품 종류', f.inp.line, lines, function (v) { f.edit('line', v as CalcInputs['line']); });
  choice(grid, '손잡이', f.inp.handle, HANDLE_NAMES, function (v) { f.edit('handle', v as CalcInputs['handle']); });
  number(grid, '전체 폭', 'W', 'mm');
  number(grid, '깊이', 'D', 'mm');
  number(grid, '천장 높이', 'H', 'mm');
  refs.nomold = choice(grid, '무몰딩 문 높이', f.inp.nomold, NOMOLD_NAMES, function (v) { f.edit('nomold', v as CalcInputs['nomold']); });
  number(grid, '서랍 칸 높이', 'zone', String(f.rules.drawer_zone));
  number(grid, '문 높이', 'door_h', '비우면 자동');   // 넣으면 이 값으로(무몰딩 문 높이·표준 문 계산보다 먼저)
  choice(grid, '드러난 옆면(EP)', String(f.inp.ep), { 0: '0', 1: '1', 2: '2' }, function (v) { f.edit('ep', intOf(v)); });
  number(grid, '옆벽 SR 왼쪽', 'sr_l', '없으면 비움');
  number(grid, '옆벽 SR 오른쪽', 'sr_r', '없으면 비움');
  syncNomold();
  const product = f.product, spec = product && parseSpec(product.spec);
  if (product && spec && f.editable) {
    const again = host.appendChild(button('dws-btn dws-calc-small', '제품 규격 다시 넣기 (' + product.spec + ')'));
    again.addEventListener('click', function () {
      f.inp.W = spec.W; f.inp.D = spec.D; f.edit('H', spec.H);
      f.render();
    });
  }
}

/* ---- 모듈 ---- */
function addButton(): HTMLButtonElement | null {
  if (!f.editable) { return null; }
  const add = button('dws-btn dws-calc-small dws-calc-add', '+ 모듈');
  add.title = '모듈 한 줄 더하기(앞 모듈 폭을 이어 받음)';
  add.disabled = f.inp.mods.length >= MAX_MODS;
  add.addEventListener('click', function () {
    const mods = f.inp.mods, last = mods[mods.length - 1];
    mods.push({ w: last ? last.w : 1000, doors: 2, drawers: 0, rods: 1 });
    opened.mods = true;
    focusNew = true;
    f.edit('mods', mods);
    f.render();
  });
  return add;
}

/** 모듈의 칸 하나. */
function modCell(m: CalcModule, no: number, [key, name, options]: typeof MOD_COLS[number]): HTMLInputElement | HTMLSelectElement {
  const box = options ? el('select') : numBox(m[key]);
  if (options) {
    options.forEach(function (v) { const o = el('option', '', v); o.value = String(v); box.appendChild(o); });
    box.value = String(m[key] || 0);
    box.disabled = !f.editable;
  }
  box.setAttribute('aria-label', no + '번 모듈 ' + name);
  box.addEventListener(options ? 'change' : 'input', function () { m[key] = intOf(box.value); f.edit('mods', f.inp.mods); });
  return box;
}

/** 모듈 한 줄을 그리고 폭 칸을 돌려준다. */
function modRow(body: HTMLElement, m: CalcModule, i: number): HTMLInputElement {
  const tr = body.appendChild(el('tr'));
  tr.appendChild(el('td', 'dws-calc-no', i + 1));
  const boxes = MOD_COLS.map(function (col) { return tr.appendChild(el('td')).appendChild(modCell(m, i + 1, col)); });
  const del = tr.appendChild(el('td')).appendChild(button('dws-calc-del', '빼기'));
  del.disabled = !f.editable;
  del.setAttribute('aria-label', (i + 1) + '번 모듈 빼기');
  del.addEventListener('click', function () { f.inp.mods.splice(i, 1); f.edit('mods', f.inp.mods); f.render(); });
  return boxes[0] as HTMLInputElement;
}

/** 남는 폭 안내와, 그 폭을 옆벽 SR 에 나눠 넣는 단추. */
function renderRest(host: HTMLElement): void {
  const row = host.appendChild(el('div', 'dws-calc-actions'));
  refs.rest = row.appendChild(el('span', 'dws-calc-sum'));
  refs.split = row.appendChild(button('dws-btn dws-calc-small dws-calc-split'));
  refs.split.addEventListener('click', function () {
    const half = refs.half;
    if (!half) { return; }
    f.inp.sr_l = half[0];
    f.edit('sr_r', half[1]);
    f.render();
  });
}

function renderMods(host: HTMLElement): void {
  const mods = f.inp.mods;
  host.appendChild(el('p', 'dws-calc-hint dws-calc-mods-note', '스케치업에서 따로 저장한 장 한 칸마다 한 줄'));
  if (!mods.length) {
    host.appendChild(el('p', 'dws-calc-empty', f.editable ? '아직 모듈이 없습니다. [+ 모듈]로 한 줄씩 더하세요.' : '모듈이 없습니다.'));
  }
  const table = host.appendChild(el('table', 'dws-calc-mods'));
  table.hidden = !mods.length;
  const hrow = el('tr');
  ['#', ...MOD_COLS.map(function (c) { return c[1]; }), ''].forEach(function (t) { hrow.appendChild(el('th', '', t)); });
  table.appendChild(el('thead')).appendChild(hrow);
  const body = table.appendChild(el('tbody'));
  const last = mods.map(function (m, i) { return modRow(body, m, i); }).pop();
  renderRest(host);
  if (focusNew && last) { last.focus(); last.select(); }   // 새 줄은 폭 칸에 바로 칠 수 있게
  focusNew = false;
}

/** 모듈 묶음 제목 — 모듈이 없으면 '모듈', 있으면 '모듈 4개 · 폭 합 3500 · 남는 폭 160'(넘치면 '넘는 폭 140'). */
function modsTitle(n: number, sum: number, rest: number | null): string {
  if (!n) { return '모듈'; }
  let t = '모듈 ' + n + '개 · 폭 합 ' + sum;
  if (rest != null) { t += rest < 0 ? ' · 넘는 폭 ' + (-rest) : ' · 남는 폭 ' + rest; }
  return t;
}

/** 남는 폭이나 넘는 폭을 알리는 글. 모듈이 아직 없으면 알리지 않는다. 전체 폭을 통째로 SR 로 채우라는 말이 되기 때문이다. */
function restText(n: number, rest: number | null): string {
  if (rest == null) { return '전체 폭을 넣으면 남는 폭을 알려 줍니다.'; }
  if (n && rest > 0) { return '남는 폭 ' + rest + ' 은 옆벽 SR 로 채울 폭입니다.'; }
  if (n && rest < 0) { return '모듈 폭 합이 전체 폭보다 ' + (-rest) + ' 큽니다.'; }
  return '';
}

/** 남는 폭을 옆벽 SR 두 쪽으로 나눈다. 모듈이 없거나 이미 옆벽 SR 을 넣었으면 권하지 않는다. */
function halves(inp: CalcInputs, rest: number | null): [number, number] | null {
  const fits = rest != null && rest > 0 && rest <= SPLIT_MAX;
  if (!fits || !f.editable || !inp.mods.length || inp.sr_l || inp.sr_r) { return null; }
  return [Math.floor(rest / 2), rest - Math.floor(rest / 2)];
}

/** 값이 바뀔 때마다 묶음 제목과 남는 폭 안내, 나눠 넣기 단추를 고친다. */
export function refresh(): void {
  const { modsLabel, rest: restEl, split, basics } = refs;
  if (!modsLabel || !restEl || !split || !basics) { return; }
  const inp = f.inp, n = inp.mods.length;
  const sum = inp.mods.reduce(function (t, m) { return t + (m.w || 0); }, 0);
  const rest = inp.W > 0 ? inp.W - sum - inp.sr_l - inp.sr_r : null;
  modsLabel.textContent = modsTitle(n, sum, rest);
  restEl.textContent = restText(n, rest);
  const half = refs.half = halves(inp, rest);
  split.hidden = !half;
  if (half) { split.textContent = '옆벽 SR 에 나눠 넣기(' + half.join('·') + ')'; }
  basics.label.textContent = basics.isOpen() ? '제품·치수' : '제품·치수: ' + basicsText(inp);
}

/** 스크롤 구역에 모듈 · 제품·치수 묶음을 그린다. */
export function build(host: HTMLElement, fctx: FormContext): void {
  f = fctx;
  refs = {};
  const mods = fold(host, 'mods', opened.mods !== false, addButton());
  refs.modsLabel = mods.label;
  renderMods(mods.body);
  const basics = fold(host, 'basics', (basicsFor && basicsFor.id === f.sheetId) ? basicsFor.open : !filled(f.inp));
  basics.onToggle = function (on) { basicsFor = { id: f.sheetId, open: on }; refresh(); };
  refs.basics = basics;
  renderBasics(basics.body);
  refresh();
}
