/** 자재 한 줄을 그리고 단추를 묶는다. 보기만 할 때는 고치는 단추를 그리지 않는다. */
import { Html, NOTHING, html, setHtml } from '../../shell/html';
import { T } from '../lib/words';
import { categoryColor, categoryWord } from './categories';
import { amountOf, isEtc, pinnedNow, round1, stateOf, stepOf } from './state';
import type { Amount, FreeLine, Material, OpenSheet } from './types';

const DISABLED = new Html(' disabled');

interface Row {
  className: string;
  name: string;
  color: string;
  note: string;
  buttons: Html[];
  modelLabel: string;
  model: Html;
  amount: Amount;
  unit: string;
}

function stepper(ctx: OpenSheet, n: number, unit: string): Html {
  const [minus, plus] = ctx.write
    ? [html`<button type="button" data-s="-1" aria-label="${T('빼기')}">−</button>`, html`<button type="button" data-s="1" aria-label="${T('더하기')}">+</button>`]
    : [NOTHING, NOTHING];
  return html`<div class="step">${minus}<div class="n">${n}</div>${plus}<span class="u">${unit}</span></div>`;
}

function onClick(row: HTMLElement, selector: string, run: () => void): void {
  row.querySelector(selector)?.addEventListener('click', run);
}

function drawRow(ctx: OpenSheet, r: Row): HTMLElement {
  const row = document.createElement('div');
  row.className = r.className + (r.amount.n > 0 ? ' has' : '');
  setHtml(row, html`
    <div class="mname"><span class="nm">${r.name}</span><small class="${r.color}">${r.note}</small>${r.buttons}</div>
    <div class="model"><div class="lbl">${r.modelLabel}</div>${r.model}</div>
    ${stepper(ctx, r.amount.n, r.unit)}`);
  row.querySelectorAll('[data-s]').forEach((b) => {
    b.addEventListener('click', () => {
      r.amount.n = Math.max(0, round1(r.amount.n + Number(b.getAttribute('data-s')) * stepOf(r.unit)));
      stateOf(ctx).none = false;
      ctx.redraw();
    });
  });
  return row;
}

const button = (className: string, text: string): Html => html`<button type="button" class="${className}">${text}</button>`;

/** 본사 목록의 모델 번호. 이 도면에서 따로 적은 번호가 있으면 끝에 붙인다. */
function modelsOf(p: Material, model: string | null): string[] {
  const models = p.models || [];
  return model && !models.includes(model) ? [...models, model] : models;
}

function chips(ctx: OpenSheet, models: string[], on: string | null, more = NOTHING): Html {
  const list = models.map((x, i) => html`<button type="button" class="chip${on === x ? ' on' : ''}" data-i="${i}"${ctx.write ? NOTHING : DISABLED}>${x}</button>`);
  return html`<div class="chips">${list}${more}</div>`;
}

function bindChips(ctx: OpenSheet, row: HTMLElement, models: string[], amount: Amount): void {
  if (!ctx.write) return;
  row.querySelectorAll('.chip[data-i]').forEach((b) => {
    b.addEventListener('click', () => {
      amount.model = models[Number(b.getAttribute('data-i'))] ?? null;
      ctx.redraw();
    });
  });
}

function askModel(ctx: OpenSheet, amount: Amount): void {
  const typed = window.prompt(T('모델 번호를 적어 주세요 (이번 도면에만 쓰여요)'));
  if (!typed?.trim()) return;
  amount.model = typed.trim().slice(0, 40);
  ctx.redraw();
}

function removeAdded(ctx: OpenSheet, p: Material): void {
  const s = stateOf(ctx);
  s.added = s.added.filter((id) => id !== p.id);
  s.dup = s.dup.filter((x) => x.pid !== p.id);
  delete s.v[p.id];
  ctx.redraw();
}

function addAnotherModel(ctx: OpenSheet, p: Material, amount: Amount): void {
  const s = stateOf(ctx);
  const used = [amount.model, ...s.dup.filter((x) => x.pid === p.id).map((x) => x.model)];
  s.dup.push({ pid: p.id, model: (p.models || []).find((m) => !used.includes(m)) || '', n: 0 });
  ctx.redraw();
}

function mainRow(ctx: OpenSheet, p: Material): HTMLElement {
  const amount = amountOf(ctx, p);
  const added = !pinnedNow(p);
  const models = modelsOf(p, amount.model);
  const row = drawRow(ctx, {
    className: 'mrow',
    name: p.name,
    color: categoryColor(p.category),
    note: added ? T('추가한 자재') : categoryWord(p.category),
    buttons: [
      added && ctx.write ? button('del', T('빼기')) : NOTHING,
      isEtc(p) || !ctx.write ? NOTHING : button('dupadd', T('+ 같은 자재 다른 번호')),
    ],
    modelLabel: p.models?.length ? T('모델 번호') : T('모델 번호 — 본사 목록에 없음'),
    model: chips(ctx, models, amount.model, ctx.write ? button('chip add', T('+ 다른 번호')) : NOTHING),
    amount,
    unit: p.unit,
  });
  bindChips(ctx, row, models, amount);
  onClick(row, '.chip.add', () => askModel(ctx, amount));
  onClick(row, '.del', () => removeAdded(ctx, p));
  onClick(row, '.dupadd', () => addAnotherModel(ctx, p, amount));
  return row;
}

function anotherModelRow(ctx: OpenSheet, p: Material, amount: Amount, index: number): HTMLElement {
  const models = modelsOf(p, amount.model);
  const row = drawRow(ctx, {
    className: 'mrow dup',
    name: p.name,
    color: categoryColor(p.category),
    note: T('같은 자재 · 다른 번호'),
    buttons: ctx.write ? [button('del', T('빼기'))] : [],
    modelLabel: T('모델 번호'),
    model: chips(ctx, models, amount.model),
    amount,
    unit: p.unit,
  });
  bindChips(ctx, row, models, amount);
  onClick(row, '.del', () => {
    stateOf(ctx).dup.splice(index, 1);
    ctx.redraw();
  });
  return row;
}

/** 자재 하나의 줄과, 같은 자재를 다른 번호로 더 쓴 줄. */
export function materialRows(ctx: OpenSheet, p: Material): HTMLElement[] {
  const others = stateOf(ctx).dup.flatMap((x, i) => (x.pid === p.id ? [anotherModelRow(ctx, p, x, i)] : []));
  return [mainRow(ctx, p), ...others];
}

/** 목록에 없어 직접 적은 줄. */
export function freeRow(ctx: OpenSheet, line: FreeLine, index: number): HTMLElement {
  const row = drawRow(ctx, {
    className: 'mrow',
    name: line.name,
    color: 'k-etc',
    note: T('직접 적음'),
    buttons: ctx.write ? [button('del', T('빼기'))] : [],
    modelLabel: T('모델 번호 (없으면 비워 두세요)'),
    model: html`<input class="etcname" type="text" maxlength="40" placeholder="${T('예: LX 오크 OK-09')}"${ctx.write ? NOTHING : DISABLED}>`,
    amount: line,
    unit: line.unit,
  });
  const input = row.querySelector('input') as HTMLInputElement;
  input.value = line.model || '';
  input.addEventListener('input', () => {
    line.model = input.value;
  });
  onClick(row, '.del', () => {
    stateOf(ctx).free.splice(index, 1);
    ctx.redraw();
  });
  return row;
}
