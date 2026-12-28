/** 품목의 옵션 줄을 읽고 고른 것을 채운다. */
import { INTERNAL_CATEGORY, norm, optionList, optionLookup, presets } from './catalog';
import type { OptionEntry } from './catalog';

export interface OptionRow {
  name: string;
  price: number;
  quantity: number;
}

/** 품목 줄에 붙여 두는 값 계산 상태. */
export interface RowPricing {
  enabled: boolean;
  product_id: number | string | null;
  option_rows: OptionRow[];
}

export type PricedRow = HTMLElement & { __erpPricing?: RowPricing };

export type TextField = HTMLInputElement | HTMLTextAreaElement;

type FindOption = (token: string) => OptionEntry | null | undefined;

// ----- 목록을 받은 뒤 줄에 반영 -----
export function presetNames(field: string): unknown[] {
  const list = (presets && Array.isArray(presets[field])) ? presets[field] : [];
  return list.map(function (p) { return p && p.name; }).filter(Boolean);
}

/** 하나 고르는 창에 넣을 목록. 값과 보이는 글이 같다. */
export function singleItems(values: unknown[] | null): { value: string; text: string }[] {
  return (values || []).filter(function (v) { return v != null && v !== ''; })
    .map(function (v) { return { value: String(v), text: String(v) }; });
}

function _choiceOf(e: OptionEntry) {
  return {
    key: e.token,
    label: e.name,
    meta: e.price > 0 ? (e.price.toLocaleString() + '원') : '',
    payload: e
  };
}

/** 옵션 여러 개 고르는 창의 묶음. 추가옵션을 카테고리별로 묶는다. */
export function buildOptionGroups() {
  const byCat: Record<string, ReturnType<typeof _choiceOf>[]> = {};
  const order: string[] = [];
  (optionList || []).forEach(function (e) {
    const c = e.category || '기타';
    if (!byCat[c]) { byCat[c] = []; order.push(c); }
    byCat[c].push(_choiceOf(e));
  });
  return order.map(function (c) { return { label: c, items: byCat[c] }; });
}

/** 추가옵션 카테고리 하나만 묶음으로 만든다(내부 칸에서 쓴다). */
export function buildCategoryOptionGroups(categoryName: string) {
  const items: ReturnType<typeof _choiceOf>[] = [];
  (optionList || []).forEach(function (e) {
    if (!e || e.category !== categoryName) return;
    items.push(_choiceOf(e));
  });
  return [{ label: categoryName, items: items }];
}

/** 칸에 쉼표로 적힌 것 가운데 목록에 있는 옵션의 key. */
function _matchedKeys(ctrl: TextField, finder: FindOption): string[] {
  const keys: string[] = [];
  String(ctrl.value || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t) return;
    const e = finder(t);
    if (e && keys.indexOf(e.token) === -1) keys.push(e.token);
  });
  return keys;
}

/** 옵션 칸에 적힌 것 가운데 목록에 있는 옵션. 고르는 창에서 미리 체크한다. */
export function currentOptionKeys(ctrl: TextField | null): string[] {
  if (!ctrl || !optionLookup) return [];
  return _matchedKeys(ctrl, function (t) {
    return optionLookup!.get(norm(t)); // 위에서 없으면 이미 돌아갔다
  });
}

/** 내부 칸에 적힌 것 가운데 그 카테고리에 있는 옵션. 고르는 창에서 미리 체크한다. */
export function currentCategoryOptionKeys(ctrl: TextField | null, categoryName: string): string[] {
  if (!ctrl) return [];
  return _matchedKeys(ctrl, function (t) {
    return _findOptionInCategory(t, categoryName);
  });
}

function _parseOptionRows(text: string): OptionRow[] {
  const rows: OptionRow[] = [];
  if (!optionLookup) return rows;
  String(text || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t) return;
    const e = optionLookup!.get(norm(t)); // 위에서 없으면 이미 돌아갔다
    if (e && e.price >= 0) rows.push({ name: e.token, price: e.price, quantity: 1 });
  });
  return rows;
}

function _optionTokenCounts(text: string, finder: FindOption): Map<string, number> {
  const counts = new Map<string, number>();
  String(text || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t || t === '상담') return;
    const e = finder(t);
    if (!e) return;
    counts.set(e.token, (counts.get(e.token) || 0) + 1);
  });
  return counts;
}

function _findOptionInCategory(value: string, categoryName: string): OptionEntry | null {
  const needle = norm(value);
  if (!needle || !optionList) return null;
  for (let i = 0; i < optionList.length; i += 1) {
    const e = optionList[i];
    if (!e || e.category !== categoryName) continue;
    if (norm(e.name) === needle || norm(e.token) === needle) return e;
  }
  return null;
}

function _parseCategoryOptionRows(row: PricedRow, field: string, categoryName: string): OptionRow[] {
  const ctrl = row.querySelector<TextField>('[data-erp="' + field + '"]');
  const rows: OptionRow[] = [];
  if (!ctrl) return rows;
  String(ctrl.value || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t || t === '상담') return;
    const e = _findOptionInCategory(t, categoryName);
    if (e && e.price >= 0) rows.push({ name: e.token, price: e.price, quantity: 1 });
  });
  return rows;
}

function _aggregateOptionRows(rows: OptionRow[]): OptionRow[] {
  const byName = new Map<string, OptionRow>();
  (rows || []).forEach(function (row) {
    if (!row || !row.name) return;
    const qty = Number(row.quantity) || 1;
    const same = byName.get(row.name);
    if (same) {
      same.quantity += qty;
      return;
    }
    byName.set(row.name, { name: row.name, price: row.price, quantity: qty });
  });
  return Array.from(byName.values());
}

export function syncOptionRows(row: PricedRow): void {
  const st = row.__erpPricing;
  if (!st) return;
  const ctrl = row.querySelector<TextField>('[data-erp="option_detail"]');
  st.option_rows = _aggregateOptionRows(
    _parseCategoryOptionRows(row, 'internal', INTERNAL_CATEGORY)
      .concat(_parseOptionRows(ctrl ? ctrl.value : ''))
  );
}

export function onOptionTextChange(row: PricedRow): void {
  syncOptionRows(row);
}

/**
 * 칸의 글을 다시 짓는다. 목록에 있는 옵션은 창에서 체크한 대로 바꾸고(같은 것을 여러 번 적었으면 그 수만큼),
 * 목록에 없는 손으로 적은 글은 남긴다. 처음에 채워 두는 '상담'은 지운다.
 */
function _rebuildField(ctrl: TextField, payloads: OptionEntry[], finder: FindOption, written: (p: OptionEntry) => string): void {
  const current = String(ctrl.value || '').trim();
  const tokens = current ? current.split(',').map(function (s) { return s.trim(); }).filter(Boolean) : [];
  const counts = _optionTokenCounts(current, finder);
  const freeTokens = tokens.filter(function (t) {
    if (t === '상담') return false;
    return !finder(t);
  });
  const combined: string[] = [];
  freeTokens.forEach(function (t) {
    if (t) combined.push(t);
  });
  (payloads || []).forEach(function (p) {
    const n = counts.get(p.token) || 1;
    for (let i = 0; i < n; i += 1) combined.push(written(p));
  });
  ctrl.value = combined.join(', ');
  ctrl.dispatchEvent(new Event('input', { bubbles: true }));
}

/** 옵션 고르는 창에서 확인을 누르면 옵션 칸을 다시 짓는다. */
export function applyOptionSelection(row: PricedRow, ctrl: TextField | null, payloads: OptionEntry[]): void {
  if (!ctrl) return;
  _rebuildField(ctrl, payloads, function (t) {
    return optionLookup ? optionLookup.get(norm(t)) : null;
  }, function (p) { return p.token; });
  onOptionTextChange(row);
}

/**
 * 내부 고르는 창에서 확인을 누르면 내부 칸을 다시 짓는다. 화면에는 카테고리를 뺀 이름만 남기고,
 * 저장할 값에는 syncOptionRows 가 '카테고리 > 이름' 으로 바꿔 담는다.
 */
export function applyCategoryOptionSelection(row: PricedRow, ctrl: TextField | null, categoryName: string, payloads: OptionEntry[]): void {
  if (!ctrl) return;
  _rebuildField(ctrl, payloads, function (t) {
    return _findOptionInCategory(t, categoryName);
  }, function (p) { return p.name; });
  syncOptionRows(row);
}
