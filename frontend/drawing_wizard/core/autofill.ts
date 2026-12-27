/** 주문에 적힌 값으로 양식 채우기. 빈 칸만 채울지 모두 덮을지, 이 시트만 할지 모든 시트에 할지 고른다. */
import { dataOf, type Answer } from './answer';
import { markDirty } from './backup';
import { API_BASE } from './config';
import { closeDialog, openDialog } from './dialog';
import { renderForm } from './form';
import { cloneSheet, currentSheet, recordUndo, sheetHistories } from './history';
import { canSave, defaults } from './load';
import type { RawForm } from './raw-types';
import { isFiniteNum } from './rules';
import { jsonFetch } from './server';
import { wiz } from './state';
import { toast } from './toast';
import type { LoadedWizard, Sheet } from './types';

type FillMode = 'empty' | 'all';
type Texts = Record<string, string | null | undefined>;
/** 바꿀 칸과 넣을 글. */
interface Change { k: string; v: string }
interface SheetChanges { index: number; changes: Change[] }

const AUTOFILL_SKIP = ['checks', 'layout', 'cell_font'];

const textOf = (value: unknown): string => (value == null ? '' : String(value));

/** 시트 하나에서 바뀔 칸들. `empty` 면 빈 칸('' · '-')만 보고, 빈 글로는 채우지 않는다. */
function autofillChanges(sheet: Sheet | null | undefined, d: RawForm | null | undefined, mode: FillMode): Change[] {
  if (!sheet || !sheet.form || !d) { return []; }
  const form = sheet.form as unknown as Texts;
  return Object.entries(d)
    .filter(function ([k]) { return !AUTOFILL_SKIP.includes(k); })
    .map(function ([k, value]): Change { return { k: k, v: textOf(value) }; })
    .filter(function ({ k, v }) {
      const now = textOf(form[k]);
      return v !== now && (mode !== 'empty' || ((now === '' || now === '-') && v !== ''));
    });
}

/** 제품마다 서버에서 받아 둔 주문 값. */
const autofillDefaultsCache: Record<number, RawForm> = {};

/** 시트에 채울 주문 값. 제품에서 만든 시트는 그 제품의 값을 받아 오고, 나머지는 주문 공통 값이다. */
function fetchSheetDefaults(sheet: Sheet | undefined): Promise<RawForm> {
  if (!sheet || !isFiniteNum(sheet.product_index)) { return Promise.resolve(defaults || {}); }
  const idx = sheet.product_index, cached = autofillDefaultsCache[idx];
  if (cached) { return Promise.resolve(cached); }
  return jsonFetch<Answer<LoadedWizard>>(API_BASE + '/drawing-wizard?item=' + idx, { headers: { 'Accept': 'application/json' } })
    .then(function (r) {
      const d = dataOf(r)?.defaults || defaults || {};
      autofillDefaultsCache[idx] = d;
      return d;
    }, function () { return defaults || {}; });
}

function picked(name: string): string | undefined { return document.querySelector<HTMLInputElement>('input[name="' + name + '"]:checked')?.value; }

function autofillOpts(): { mode: FillMode; scope: 'current' | 'all' } {
  return {
    mode: picked('dws-autofill-mode') === 'all' ? 'all' : 'empty',
    scope: picked('dws-autofill-scope') === 'all' ? 'all' : 'current',
  };
}

/** 미리 센 것. 세는 중에는 그 셈을 가리키는 빈 객체다. */
let autofillPlan: SheetChanges[] | object | null = null;

/** 고른 방식으로 바뀔 칸을 미리 세어 창에 보여 준다. */
function refreshAutofillPreview(): void {
  const o = autofillOpts();
  const countEl = document.getElementById('dws-autofill-count');
  const okBtn = document.getElementById('dws-autofill-apply') as HTMLButtonElement | null;
  const targets = (o.scope === 'all') ? wiz.state.sheets.map(function (_s, i) { return i; }) : [wiz.current];
  if (countEl) { countEl.textContent = '바뀔 칸을 세는 중…'; }
  if (okBtn) { okBtn.disabled = true; }
  const token = {};
  autofillPlan = token;
  void Promise.all(targets.map(function (i) { return fetchSheetDefaults(wiz.state.sheets[i]); })).then(function (ds) {
    if (autofillPlan !== token) { return; }   // 세는 사이에 고른 것이 바뀌었거나 창을 닫았다
    const plan = targets.map(function (i, n): SheetChanges { return { index: i, changes: autofillChanges(wiz.state.sheets[i], ds[n], o.mode) }; })
      .filter(function (one) { return one.changes.length > 0; });
    const total = plan.reduce(function (sum, one) { return sum + one.changes.length; }, 0);
    autofillPlan = plan;
    if (countEl) {
      countEl.textContent = total
        ? ('바뀔 칸 ' + total + '개' + (o.scope === 'all' ? ' (시트 ' + plan.length + '장)' : ''))
        : '바뀔 칸이 없습니다.';
    }
    if (okBtn) { okBtn.disabled = !total; }
  });
}

function autofillDialog(): HTMLDialogElement | null { return document.getElementById('dws-autofill-dialog') as HTMLDialogElement | null; }

function closeAutofillDialog(): void {
  const dlg = autofillDialog();
  autofillPlan = null;
  if (dlg) { closeDialog(dlg); }
}

/** 고치기 앞의 사본을 남긴다. 보고 있지 않은 시트는 그 시트의 이력에 넣어, 그 시트로 가서 Ctrl+Z 로 되돌릴 수 있다. */
function keepBefore(sheet: Sheet, index: number): void {
  if (index === wiz.current) { recordUndo(); return; }
  if (!sheet.id) { return; }
  const h = sheetHistories[sheet.id] || (sheetHistories[sheet.id] = { undo: [], redo: [] });
  h.undo.push(cloneSheet(sheet));
  if (h.undo.length > 50) { h.undo.shift(); }
  h.redo.length = 0;
}

/** 미리 센 대로 채운다. */
function applyAutofill(): void {
  const plan = autofillPlan;
  if (!Array.isArray(plan) || !plan.length) { return; }
  let total = 0;
  (plan as SheetChanges[]).forEach(function (p) {
    const sheet = wiz.state.sheets[p.index];
    if (!sheet) { return; }
    keepBefore(sheet, p.index);
    p.changes.forEach(function (c) { (sheet.form as unknown as Texts)[c.k] = c.v; total++; });
  });
  closeAutofillDialog();
  renderForm();
  markDirty();
  toast('자동 채움 완료 — ' + total + '칸 변경');
}

/** 방식을 고르는 창을 연다. 처음에는 늘 '빈 칸만 · 이 시트만'이다. */
export function autofill(): void {
  if (!canSave || !currentSheet()) { return; }
  const dlg = autofillDialog();
  if (!dlg) { return; }
  ['dws-autofill-mode-empty', 'dws-autofill-scope-current'].forEach(function (id) {
    const radio = document.getElementById(id) as HTMLInputElement | null;
    if (radio) { radio.checked = true; }
  });
  openDialog(dlg);
  refreshAutofillPreview();
}

export function wireAutofillDialog(): void {
  const dlg = autofillDialog();
  if (!dlg) { return; }
  dlg.addEventListener('change', function (e) {
    const name = e.target instanceof HTMLInputElement ? e.target.name : '';
    if (name.indexOf('dws-autofill-') === 0) { refreshAutofillPreview(); }
  });
  document.getElementById('dws-autofill-apply')!.addEventListener('click', applyAutofill);
  document.getElementById('dws-autofill-cancel')!.addEventListener('click', closeAutofillDialog);
}
