/** 품목의 옵션 줄을 읽고 고른 것을 채운다. */
import { INTERNAL_CATEGORY, _norm, _optionList, _optionLookup, _presets } from './catalog';

// ----- 카탈로그 로드 후 행 동기화 -----
export function _presetNames(field) {
  const list = (_presets && Array.isArray(_presets[field])) ? _presets[field] : [];
  return list.map(function (p) { return p && p.name; }).filter(Boolean);
}

/** 단일 피커용 항목 변환: 값/표시 동일한 평면 목록. */
export function _singleItems(values) {
  return (values || []).filter(function (v) { return v != null && v !== ''; })
    .map(function (v) { return { value: String(v), text: String(v) }; });
}

/** 옵션 다중 피커용 그룹: _optionList를 카테고리별로 묶고 토큰을 key로 사용. */
export function _buildOptionGroups() {
  const byCat = {};
  const order = [];
  (_optionList || []).forEach(function (e) {
    const c = e.category || '기타';
    if (!byCat[c]) { byCat[c] = []; order.push(c); }
    byCat[c].push({
      key: e.token,
      label: e.name,
      meta: e.price > 0 ? (e.price.toLocaleString() + '원') : '',
      payload: e
    });
  });
  return order.map(function (c) { return { label: c, items: byCat[c] }; });
}

/** 특정 추가옵션 카테고리를 다중 피커 그룹으로 변환한다(내부구성 전용). */
export function _buildCategoryOptionGroups(categoryName) {
  const items = [];
  (_optionList || []).forEach(function (e) {
    if (!e || e.category !== categoryName) return;
    items.push({
      key: e.token,
      label: e.name,
      meta: e.price > 0 ? (e.price.toLocaleString() + '원') : '',
      payload: e
    });
  });
  return [{ label: categoryName, items: items }];
}

/** 현재 옵션 칸 텍스트에서 카탈로그와 매칭되는 토큰(피커 사전선택 key)을 추출. */
export function _currentOptionKeys(ctrl) {
  const keys = [];
  if (!ctrl || !_optionLookup) return keys;
  String(ctrl.value || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t) return;
    const e = _optionLookup.get(_norm(t));
    if (e && keys.indexOf(e.token) === -1) keys.push(e.token);
  });
  return keys;
}

/** 현재 카테고리 필드 텍스트에서 카탈로그와 매칭되는 토큰(피커 사전선택 key)을 추출. */
export function _currentCategoryOptionKeys(ctrl, categoryName) {
  const keys = [];
  if (!ctrl) return keys;
  String(ctrl.value || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t) return;
    const e = _findOptionInCategory(t, categoryName);
    if (e && keys.indexOf(e.token) === -1) keys.push(e.token);
  });
  return keys;
}

function _parseOptionRows(text) {
  const rows = [];
  if (!_optionLookup) return rows;
  String(text || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t) return;
    const e = _optionLookup.get(_norm(t));
    if (e && e.price >= 0) rows.push({ name: e.token, price: e.price, quantity: 1 });
  });
  return rows;
}

function _optionTokenCounts(text, finder) {
  const counts = new Map();
  String(text || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t || t === '상담') return;
    const e = finder(t);
    if (!e) return;
    counts.set(e.token, (counts.get(e.token) || 0) + 1);
  });
  return counts;
}

function _findOptionInCategory(value, categoryName) {
  const needle = _norm(value);
  if (!needle || !_optionList) return null;
  for (let i = 0; i < _optionList.length; i += 1) {
    const e = _optionList[i];
    if (!e || e.category !== categoryName) continue;
    if (_norm(e.name) === needle || _norm(e.token) === needle) return e;
  }
  return null;
}

function _parseCategoryOptionRows(row, field, categoryName) {
  const ctrl = row.querySelector('[data-erp="' + field + '"]');
  const rows = [];
  if (!ctrl) return rows;
  String(ctrl.value || '').split(',').forEach(function (tok) {
    const t = tok.trim();
    if (!t || t === '상담') return;
    const e = _findOptionInCategory(t, categoryName);
    if (e && e.price >= 0) rows.push({ name: e.token, price: e.price, quantity: 1 });
  });
  return rows;
}

function _aggregateOptionRows(rows) {
  const byName = new Map();
  (rows || []).forEach(function (row) {
    if (!row || !row.name) return;
    const qty = Number(row.quantity) || 1;
    if (byName.has(row.name)) {
      byName.get(row.name).quantity += qty;
      return;
    }
    byName.set(row.name, { name: row.name, price: row.price, quantity: qty });
  });
  return Array.from(byName.values());
}

export function _syncOptionRows(row) {
  const st = row.__erpPricing;
  if (!st) return;
  const ctrl = row.querySelector('[data-erp="option_detail"]');
  st.option_rows = _aggregateOptionRows(
    _parseCategoryOptionRows(row, 'internal', INTERNAL_CATEGORY)
      .concat(_parseOptionRows(ctrl ? ctrl.value : ''))
  );
}

export function _onOptionTextChange(row) {
  _syncOptionRows(row);
}

/**
 * 다중 피커 확인 → 옵션 칸 재구성. 카탈로그 옵션은 피커가 SSOT로 관리(체크/해제),
 * 카탈로그에 없는 자유 입력 토큰은 보존. 기본 placeholder '상담'은 제거.
 */
export function _applyOptionSelection(row, ctrl, payloads) {
  if (!ctrl) return;
  const current = String(ctrl.value || '').trim();
  const tokens = current ? current.split(',').map(function (s) { return s.trim(); }).filter(Boolean) : [];
  const counts = _optionTokenCounts(current, function (t) {
    return _optionLookup ? _optionLookup.get(_norm(t)) : null;
  });
  const freeTokens = tokens.filter(function (t) {
    if (t === '상담') return false;
    return !_optionLookup || !_optionLookup.has(_norm(t));
  });
  const combined = [];
  freeTokens.forEach(function (t) {
    if (t) combined.push(t);
  });
  (payloads || []).forEach(function (p) {
    const n = counts.get(p.token) || 1;
    for (let i = 0; i < n; i += 1) combined.push(p.token);
  });
  ctrl.value = combined.join(', ');
  ctrl.dispatchEvent(new Event('input', { bubbles: true }));
  _onOptionTextChange(row);
}

/**
 * 내부 다중 피커 확인 → 내부 칸 재구성. 화면에는 카테고리 없는 이름만 남기고,
 * 저장 시에는 _syncOptionRows가 내부구성 토큰으로 변환해 스냅샷에 담는다.
 */
export function _applyCategoryOptionSelection(row, ctrl, categoryName, payloads) {
  if (!ctrl) return;
  const current = String(ctrl.value || '').trim();
  const tokens = current ? current.split(',').map(function (s) { return s.trim(); }).filter(Boolean) : [];
  const counts = _optionTokenCounts(current, function (t) {
    return _findOptionInCategory(t, categoryName);
  });
  const freeTokens = tokens.filter(function (t) {
    if (t === '상담') return false;
    return !_findOptionInCategory(t, categoryName);
  });
  const combined = [];
  freeTokens.forEach(function (t) {
    if (t) combined.push(t);
  });
  (payloads || []).forEach(function (p) {
    const n = counts.get(p.token) || 1;
    for (let i = 0; i < n; i += 1) combined.push(p.name);
  });
  ctrl.value = combined.join(', ');
  ctrl.dispatchEvent(new Event('input', { bubbles: true }));
  _syncOptionRows(row);
}
