// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 주문에 적힌 값으로 양식 채우기. */
import { markDirty } from './backup';
import { API_BASE } from './config';
import { renderForm } from './form';
import { cloneSheet, currentSheet, recordUndo, sheetHistories } from './history';
import { canSave, defaults } from './load';
import { isFiniteNum } from './rules';
import { jsonFetch } from './server';
import { wiz } from './state';
import { toast } from './toast';

/* ---- 자동 채움(주문 데이터 → 폼) — 빈 칸만/모두 덮어쓰기 · 이 시트만/모든 시트 ---- */
const AUTOFILL_SKIP = { checks: 1, layout: 1, cell_font: 1 };

/** 시트 하나에 대해 바뀔 칸 목록을 센다. mode='empty' 면 빈 칸('', '-')만 대상. */
function autofillChanges(sheet, d, mode) {
  const out = [];
  if (!sheet || !sheet.form || !d) { return out; }
  Object.keys(d).forEach(function (k) {
    if (AUTOFILL_SKIP[k]) { return; }
    const nv = (d[k] == null) ? '' : String(d[k]);
    const cur = (sheet.form[k] == null) ? '' : String(sheet.form[k]);
    if (nv === cur) { return; }
    if (mode === 'empty' && cur !== '' && cur !== '-') { return; }
    if (mode === 'empty' && nv === '') { return; }
    out.push({ k: k, v: nv });
  });
  return out;
}

/** 시트별 주문 데이터: 제품 시트는 그 제품(item=index) 기본값, 그 외는 공통 defaults. 캐시 사용. */
const autofillDefaultsCache = {};

function fetchSheetDefaults(sheet) {
  if (!sheet || !isFiniteNum(sheet.product_index)) { return Promise.resolve(defaults || {}); }
  const idx = sheet.product_index;
  if (autofillDefaultsCache[idx]) { return Promise.resolve(autofillDefaultsCache[idx]); }
  return jsonFetch(API_BASE + '/drawing-wizard?item=' + idx, { headers: { 'Accept': 'application/json' } })
    .then(function (r) {
      const d = (r.status === 200 && r.data && r.data.success && r.data.data && r.data.data.defaults)
        ? r.data.data.defaults : (defaults || {});
      autofillDefaultsCache[idx] = d;
      return d;
    }, function () { return defaults || {}; });
}

function autofillOpts() {
  let mode = 'empty', scope = 'current';
  const m = document.querySelector('input[name="dws-autofill-mode"]:checked');
  const sc = document.querySelector('input[name="dws-autofill-scope"]:checked');
  if (m && m.value === 'all') { mode = 'all'; }
  if (sc && sc.value === 'all') { scope = 'all'; }
  return { mode: mode, scope: scope };
}

let autofillPlan = null; // [{ index, changes }]

/** 선택한 방식으로 바뀔 칸 수를 미리 계산해 다이얼로그에 보여준다. */
function refreshAutofillPreview() {
  const o = autofillOpts();
  const countEl = document.getElementById('dws-autofill-count');
  const okBtn = document.getElementById('dws-autofill-apply');
  const targets = (o.scope === 'all') ? wiz.state.sheets.map(function (s, i) { return i; }) : [wiz.current];
  if (countEl) { countEl.textContent = '바뀔 칸을 세는 중…'; }
  if (okBtn) { okBtn.disabled = true; }
  const token = {};
  autofillPlan = token;
  Promise.all(targets.map(function (i) { return fetchSheetDefaults(wiz.state.sheets[i]); })).then(function (ds) {
    if (autofillPlan !== token) { return; }   // 그 사이 옵션이 바뀜
    let plan = [], total = 0;
    targets.forEach(function (i, n) {
      const ch = autofillChanges(wiz.state.sheets[i], ds[n], o.mode);
      if (ch.length) { plan.push({ index: i, changes: ch }); total += ch.length; }
    });
    autofillPlan = plan;
    if (countEl) {
      countEl.textContent = total
        ? ('바뀔 칸 ' + total + '개' + (o.scope === 'all' ? ' (시트 ' + plan.length + '장)' : ''))
        : '바뀔 칸이 없습니다.';
    }
    if (okBtn) { okBtn.disabled = !total; }
  });
}

function closeAutofillDialog() {
  const dlg = document.getElementById('dws-autofill-dialog');
  autofillPlan = null;
  if (!dlg) { return; }
  if (dlg.close) { try { dlg.close(); } catch (_) { dlg.removeAttribute('open'); } } else { dlg.removeAttribute('open'); }
}

/** 미리 센 계획을 적용한다. 현재 시트는 recordUndo(실행 취소 가능), 다른 시트는 값만 바꾼다
    (실행 취소 스택은 현재 시트 단위 설계 — 시트 전환 시 비워진다). */
function applyAutofill() {
  const plan = autofillPlan;
  if (!Array.isArray(plan) || !plan.length) { return; }
  let total = 0;
  plan.forEach(function (p) {
    const sheet = wiz.state.sheets[p.index];
    if (!sheet) { return; }
    if (p.index === wiz.current) { recordUndo(); }
    else if (sheet.id) {   // 다른 시트도 그 시트 이력에 스냅샷을 남겨, 그 시트로 가서 Ctrl+Z 로 되돌릴 수 있게
      const h = sheetHistories[sheet.id] || (sheetHistories[sheet.id] = { undo: [], redo: [] });
      h.undo.push(cloneSheet(sheet));
      if (h.undo.length > 50) { h.undo.shift(); }
      h.redo.length = 0;
    }
    p.changes.forEach(function (c) { sheet.form[c.k] = c.v; total++; });
  });
  closeAutofillDialog();
  renderForm();
  markDirty();
  toast('자동 채움 완료 — ' + total + '칸 변경');
}

/** 자동 채움 버튼 → 방식·범위를 고르는 다이얼로그(기본 = 빈 칸만 · 이 시트만). */
function autofill() {
  if (!canSave || !currentSheet()) { return; }
  const dlg = document.getElementById('dws-autofill-dialog');
  if (!dlg) { return; }
  const m = document.getElementById('dws-autofill-mode-empty');
  const sc = document.getElementById('dws-autofill-scope-current');
  if (m) { m.checked = true; }
  if (sc) { sc.checked = true; }
  if (dlg.showModal) {
    try { dlg.showModal(); } catch (_) { dlg.setAttribute('open', ''); }
  } else {
    dlg.setAttribute('open', '');
  }
  refreshAutofillPreview();
}

function wireAutofillDialog() {
  const dlg = document.getElementById('dws-autofill-dialog');
  if (!dlg) { return; }
  dlg.addEventListener('change', function (e) {
    if (e.target && e.target.name && e.target.name.indexOf('dws-autofill-') === 0) { refreshAutofillPreview(); }
  });
  document.getElementById('dws-autofill-apply').addEventListener('click', applyAutofill);
  document.getElementById('dws-autofill-cancel').addEventListener('click', closeAutofillDialog);
}
