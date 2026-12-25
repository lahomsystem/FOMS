/** 규격으로 제품 값을 셈해 채운다. */
import { offer } from '../../shell/hub';
import {
  FIELD_LABELS,
  INTERNAL_CATEGORY,
  PRESET_FIELDS,
  _ensureCatalog,
  _findProductByName,
  _isLahomOrderer,
  _productNames,
} from './catalog';
import {
  _applyCategoryOptionSelection,
  _applyOptionSelection,
  _buildCategoryOptionGroups,
  _buildOptionGroups,
  _currentCategoryOptionKeys,
  _currentOptionKeys,
  _onOptionTextChange,
  _presetNames,
  _singleItems,
  _syncOptionRows,
} from './options';

/** 복합 W 표기에서 계산폭(mm)을 산출: 모든 숫자 토큰을 합산(괄호 내부는 분해의 일부로 보고 제외). */
function _computeWidthMm(row) {
  const firstW = row.querySelector('.erp-spec-row [data-erp="spec_width"]');
  const raw = firstW ? String(firstW.value || '').trim() : '';
  if (!raw) return 0;
  // 괄호 안 분해 표기(예: 5700(2402+1864+1638))는 앞 총폭이 합과 같으므로 괄호 부분 제거 후 합산
  const stripped = raw.replace(/\([^)]*\)/g, ' ');
  const tokens = stripped.match(/\d+(?:\.\d+)?/g);
  if (!tokens || !tokens.length) return 0;
  let sum = 0;
  for (let i = 0; i < tokens.length; i++) sum += Number(tokens[i]) || 0;
  return Math.round(sum);
}

// ----- DOM 강화(▾ 트리거 + 피커) -----
/**
 * 기존 입력 컨트롤(textarea/input)을 보존한 채 우측에 ▾ 트리거 버튼을 붙인다.
 * 컨트롤을 .erp-calc-field 래퍼로 감싸 트리거를 우상단에 절대배치 → textarea가
 * 늘어나도 트리거 위치는 고정. onOpen(anchorEl)에서 ErpSpecPicker를 연다.
 */
function _attachTrigger(control, label, onOpen) {
  if (!control || control.dataset.erpCalcTrigger === '1') return;
  control.dataset.erpCalcTrigger = '1';
  control.classList.add('erp-calc-has-trigger');
  const wrap = document.createElement('div');
  wrap.className = 'erp-calc-field';
  control.parentNode.insertBefore(wrap, control);
  wrap.appendChild(control);
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'erp-calc-trigger';
  btn.tabIndex = -1;
  btn.setAttribute('aria-label', label + ' 목록 열기');
  btn.innerHTML = '<span aria-hidden="true">▾</span>';
  btn.addEventListener('click', function (e) {
    e.preventDefault();
    onOpen(wrap);
  });
  wrap.appendChild(btn);
}

function _enhanceProductField(row) {
  const input = row.querySelector('[data-erp="product_name"]'); // 제품명은 항상 input
  if (input) _attachTrigger(input, '제품명', function (anchor) { _openProductPicker(row, anchor); });
}

function _enhancePresetFields(row) {
  PRESET_FIELDS.forEach(function (field) {
    const ctrl = row.querySelector('[data-erp="' + field + '"]');
    if (ctrl) _attachTrigger(ctrl, FIELD_LABELS[field] || field, function (anchor) { _openPresetPicker(row, field, anchor); });
  });
}

function _enhanceOptionField(row) {
  const ctrl = row.querySelector('[data-erp="option_detail"]');
  if (ctrl) _attachTrigger(ctrl, '옵션', function (anchor) { _openOptionPicker(row, anchor); });
}

function _populateRow(row) {
  _resolveProduct(row, false);   // 로드 시: 저장된 제품명 → product_id 확정(손잡이 자동입력 금지)
  _onOptionTextChange(row);      // 로드 시: 콤마 텍스트 → option_rows 재구성
}

// ----- 이벤트 -----
function _setTextControl(ctrl, value) {
  if (!ctrl) return;
  ctrl.value = value;
  ctrl.dispatchEvent(new Event('input', { bubbles: true }));
}

/** 제품명에 따라 손잡이 자동 입력(슬라이딩 > 피닉스바 > 푸쉬). 미해당이면 손잡이 보존. */
function _autoFillHandle(row, product) {
  const name = String((product && product.name) || '');
  let handle = '';
  if (name.indexOf('슬라이딩') >= 0) handle = '슬라이딩';
  else if (name.indexOf('피닉스바') >= 0) handle = '피닉스바';
  else if (name.indexOf('푸쉬') >= 0) handle = '푸쉬';
  if (!handle) return;
  const hInput = row.querySelector('[data-erp="handle"]');
  if (hInput) _setTextControl(hInput, handle);
}

/** 제품명 텍스트 → product_id/enabled 해석(저장 스냅샷용). allowHandleFill=true이고 제품이 새로 바뀌면 손잡이 자동입력. */
function _resolveProduct(row, allowHandleFill) {
  const st = row.__erpPricing;
  if (!st) return;
  const input = row.querySelector('[data-erp="product_name"]');
  const name = input ? String(input.value || '').trim() : '';
  const prod = name ? _findProductByName(name) : null;
  const prevId = st.product_id;
  if (prod) {
    const newId = Number(prod.id);
    if (prevId !== newId && allowHandleFill) _autoFillHandle(row, prod);
    st.product_id = newId;
    st.enabled = true;
  } else {
    st.product_id = null;
    st.enabled = false;
  }
}

// ----- 피커 오픈 핸들러(카탈로그 준비 보장 후 ErpSpecPicker 호출) -----
function _openProductPicker(row, anchor) {
  if (!window.ErpSpecPicker) return;
  _ensureCatalog().then(function () {
    const input = row.querySelector('[data-erp="product_name"]');
    window.ErpSpecPicker.openSingle({
      title: '제품 선택',
      anchor: anchor,
      current: input ? input.value : '',
      topItems: _singleItems(_productNames || []),
      onPick: function (value) { _setTextControl(input, value); } // input 리스너가 제품 해석/손잡이 자동
    });
  });
}

function _openPresetPicker(row, field, anchor) {
  if (!window.ErpSpecPicker) return;
  _ensureCatalog().then(function () {
    const ctrl = row.querySelector('[data-erp="' + field + '"]');
    if (field === 'internal') {
      window.ErpSpecPicker.openMulti({
        title: '내부 선택',
        groups: _buildCategoryOptionGroups(INTERNAL_CATEGORY),
        selectedKeys: _currentCategoryOptionKeys(ctrl, INTERNAL_CATEGORY),
        onConfirm: function (payloads) { _applyCategoryOptionSelection(row, ctrl, INTERNAL_CATEGORY, payloads); }
      });
      return;
    }
    const values = _presetNames(field);
    window.ErpSpecPicker.openSingle({
      title: (FIELD_LABELS[field] || field) + ' 선택',
      anchor: anchor,
      current: ctrl ? ctrl.value : '',
      topItems: _singleItems(values),
      onPick: function (value) { _setTextControl(ctrl, value); }
    });
  });
}

function _openOptionPicker(row, anchor) {
  if (!window.ErpSpecPicker) return;
  _ensureCatalog().then(function () {
    const ctrl = row.querySelector('[data-erp="option_detail"]');
    window.ErpSpecPicker.openMulti({
      title: '옵션 선택',
      anchor: anchor,
      groups: _buildOptionGroups(),
      selectedKeys: _currentOptionKeys(ctrl),
      onConfirm: function (payloads) { _applyOptionSelection(row, ctrl, payloads); }
    });
  });
}

function _manualPriceFromRow(row) {
  const priceInput = row.querySelector('[data-erp="price"]');
  if (!priceInput) return 0;
  const digits = String(priceInput.value || '').replace(/[^0-9]/g, '');
  return digits ? parseInt(digits, 10) : 0;
}

function _bindRow(row) {
  // 위임: 내부/옵션 텍스트 직접편집 → 스냅샷 option_rows 재파싱
  row.addEventListener('input', function (e) {
    const t = e.target;
    if (!t || !t.matches) return;
    if (t.matches('[data-erp="internal"]')) _syncOptionRows(row);
    else if (t.matches('[data-erp="option_detail"]')) _onOptionTextChange(row);
  });
  const pInput = row.querySelector('[data-erp="product_name"]');
  if (pInput) {
    // 직접 타이핑 또는 피커 선택 모두 input 이벤트로 들어옴 → 즉시 해석(손잡이 자동입력 허용)
    pInput.addEventListener('input', function () { _resolveProduct(row, true); });
    pInput.addEventListener('change', function () { _resolveProduct(row, true); });
  }
}

// ----- 공개 API -----
const ErpSpecCalc = {
  enhanceItemRow: function (row, item) {
    if (!window.ERP_SPEC_PICKER_ENABLED || !_isLahomOrderer()) return;
    if (!row || row.dataset.erpCalcEnhanced === '1') return;
    row.dataset.erpCalcEnhanced = '1';
    const pricing = (item && item.pricing && typeof item.pricing === 'object') ? item.pricing : null;
    row.__erpPricing = {
      enabled: pricing ? pricing.enabled !== false && !!pricing.product_id : false,
      product_id: pricing ? (pricing.product_id || null) : null,
      option_rows: (pricing && Array.isArray(pricing.option_rows)) ? pricing.option_rows : []
    };
    _enhanceProductField(row);
    _enhancePresetFields(row);
    _enhanceOptionField(row);
    _bindRow(row);
    _ensureCatalog().then(function () {
      _populateRow(row);
    }).catch(function (e) {
      console.warn('[erp-spec-calc] 카탈로그 로드 실패(직접입력만 가능)', e);
    });
  },

  /** 저장 스냅샷 수집: 금액은 항상 수동 입력이므로 manual_override 고정 + computed=수동 금액. */
  collectPricing: function (row, obj) {
    if (!window.ERP_SPEC_PICKER_ENABLED || !_isLahomOrderer()) return;
    const st = row && row.__erpPricing;
    if (!st || !st.enabled || !st.product_id) return; // 레거시/직접입력 항목은 pricing 미첨부
    const manualPrice = _manualPriceFromRow(row);
    const widthMm = _computeWidthMm(row);
    obj.pricing = {
      enabled: true,
      product_id: st.product_id,
      width_mm: widthMm,
      base_components: [{
        mode: 'select', productId: st.product_id, widthMm: widthMm,
        widthInput: String(widthMm), additionalFees: []
      }],
      option_rows: st.option_rows || [],
      coupon_value: 0,
      manual_override: true,
      computed: {
        base_price: manualPrice,
        additional_price: 0,
        total_price: manualPrice,
        final_price: manualPrice
      },
      source: 'erp_spec_calc',
      computed_at: new Date().toISOString()
    };
  },

  refreshForOrderer: function (root) {
    _enhanceExistingRows(root || document);
  }
};

function _enhanceExistingRows(root) {
  if (!window.ERP_SPEC_PICKER_ENABLED) return;
  const scope = (root && typeof root.querySelectorAll === 'function') ? root : document;
  const rows = scope.querySelectorAll('#erp-items .erp-item-row');
  rows.forEach(function (row) {
    if (_isLahomOrderer() && !row.__erpPricing) {
      ErpSpecCalc.enhanceItemRow(row, {});
    }
  });
}

export function startSpecCalc(): void {
  if (window.__erpSpecCalcBound) return;
  window.__erpSpecCalcBound = true;

  offer('ErpSpecCalc', ErpSpecCalc, { forOldScripts: true });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { _enhanceExistingRows(document); });
  } else {
    setTimeout(function () { _enhanceExistingRows(document); }, 0);
  }
  document.addEventListener('foms:main-content-swapped', function () {
    setTimeout(function () { _enhanceExistingRows(document); }, 0);
  });
}
