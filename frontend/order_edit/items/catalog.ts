/** 제품과 옵션 목록을 받아 찾기 쉽게 묶는다. */

// 단일 피커로 강화할 텍스트 칸(제품명은 별도 처리, 옵션은 다중 피커 처리).
export const PRESET_FIELDS = ['color', 'handle', 'internal', 'misc'];
export const FIELD_LABELS = { color: '색상', handle: '손잡이', internal: '내부', misc: '기타 / 설치위치' };
export const INTERNAL_CATEGORY = '내부구성'; // 내부 칸 데이터 출처(추가옵션 카테고리명)

let _catalogPromise = null;
export let _productNames = null; // [name] (trim, 제품명 피커용)
let _productByName = null; // Map<normName, product>
export let _presets = null; // {field: [{id,name}]}
export let _optionList = null; // [{name, price, category, token}] (추가옵션 평면화)
let _optionsByCategory = null; // {categoryName: [optionName,...]}
export let _optionLookup = null; // Map<normToken|normName, optionEntry>

// ----- lazy 로더 -----
function _fetchJson(url) {
  return fetch(url, { headers: { 'Accept': 'application/json' } })
    .then(function (r) { return r.json(); });
}

/** 매칭 정규화: 공백 제거 + '›'→'>' 통일 + 소문자. */
export function _norm(s) {
  return String(s == null ? '' : s).replace(/\s+/g, '').replace(/›/g, '>').toLowerCase();
}

function _structuredOrdererName(structuredData) {
  const parties = structuredData && structuredData.parties;
  const orderer = parties && parties.orderer;
  if (!orderer) return '';
  if (typeof orderer === 'string') return orderer;
  return orderer.name || orderer.value || '';
}

function _currentOrdererName() {
  const direct = document.getElementById('erp-orderer-direct');
  const selectEl = document.getElementById('erp-orderer-select');
  const input = document.getElementById('erp-orderer');
  if (direct && direct.checked && input) return input.value || '';
  if (selectEl) return selectEl.value || '';
  return input ? input.value : '';
}

export function _isLahomOrderer(structuredData) {
  const ordererName = structuredData ? _structuredOrdererName(structuredData) : _currentOrdererName();
  return String(ordererName || '') === '라홈';
}

function _buildOptionIndex(cats) {
  _optionList = [];
  _optionsByCategory = {};
  _optionLookup = new Map();
  cats.forEach(function (cat) {
    const catName = (cat && cat.name) ? String(cat.name) : '';
    const names = [];
    (cat && cat.options ? cat.options : []).forEach(function (o) {
      if (!(o && o.name)) return;
      const entry = {
        name: String(o.name),
        price: Number(o.price) || 0,
        category: catName,
        token: (catName ? catName + ' > ' : '') + o.name
      };
      _optionList.push(entry);
      names.push(entry.name);
      _optionLookup.set(_norm(entry.token), entry);
      const nk = _norm(entry.name);
      if (!_optionLookup.has(nk)) _optionLookup.set(nk, entry); // 이름 단독 매칭(첫 항목 우선)
    });
    if (catName) _optionsByCategory[catName] = names;
  });
}

function _buildProductIndex(products) {
  _productNames = [];
  _productByName = new Map();
  (products || []).forEach(function (p) {
    const nm = String((p && p.name) || '').trim();
    if (!nm) return;
    _productNames.push(nm);
    const k = _norm(nm);
    if (!_productByName.has(k)) _productByName.set(k, p);
  });
  _productNames.sort(function (a, b) { return a < b ? -1 : (a > b ? 1 : 0); });
}

export function _ensureCatalog() {
  if (_catalogPromise) return _catalogPromise;
  _catalogPromise = Promise.all([
    _fetchJson('/api/wdcalculator/products').then(function (d) {
      _buildProductIndex((d && d.success && Array.isArray(d.products)) ? d.products : []);
    }).catch(function () { _buildProductIndex([]); }),
    _fetchJson('/api/wdcalculator/spec-field-presets').then(function (d) {
      _presets = (d && d.success && d.spec_field_presets) ? d.spec_field_presets : {};
    }).catch(function () { _presets = {}; }),
    _fetchJson('/api/wdcalculator/additional-options/categories').then(function (d) {
      _buildOptionIndex((d && d.success && Array.isArray(d.categories)) ? d.categories : []);
    }).catch(function () { _buildOptionIndex([]); })
  ]);
  return _catalogPromise;
}

// ----- 유틸 -----
export function _findProductByName(name) {
  if (!_productByName) return null;
  return _productByName.get(_norm(name)) || null;
}
