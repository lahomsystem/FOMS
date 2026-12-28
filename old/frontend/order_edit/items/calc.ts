/** 규격으로 제품 값을 셈해 채운다. */
import { ask, offer } from '../../shell/hub';
import { ensureCatalog, findProductByName, isLahomOrderer } from './catalog';
import { enhanceOptionField, enhancePresetFields, enhanceProductField, setTextControl } from './calc-fields';
import { onOptionTextChange, syncOptionRows } from './options';
import type { PricedRow, RowPricing, TextField } from './options';

interface SavedItem {
  pricing?: Partial<RowPricing> | null;
}

/** 고르는 창 기능을 켰는지. 화면이 적어 준다. */
const pickerOn = (): boolean => !!ask<boolean>('ERP_SPEC_PICKER_ENABLED');

/** 여러 폭을 적은 W 칸에서 계산에 쓸 폭(mm)을 낸다. 적힌 숫자를 모두 더하되 괄호 안은 총폭을 풀어 쓴 것이라 뺀다. */
function _computeWidthMm(row: HTMLElement): number {
  const firstW = row.querySelector<TextField>('.erp-spec-row [data-erp="spec_width"]');
  const raw = firstW ? String(firstW.value || '').trim() : '';
  if (!raw) return 0;
  // 예: 5700(2402+1864+1638) 은 괄호 앞 총폭이 안의 합과 같다
  const stripped = raw.replace(/\([^)]*\)/g, ' ');
  const tokens = stripped.match(/\d+(?:\.\d+)?/g);
  if (!tokens || !tokens.length) return 0;
  let sum = 0;
  for (let i = 0; i < tokens.length; i++) sum += Number(tokens[i]) || 0;
  return Math.round(sum);
}

function _populateRow(row: PricedRow): void {
  _resolveProduct(row, false);   // 불러올 때: 저장된 제품명으로 제품 번호를 정한다(손잡이는 채우지 않는다)
  onOptionTextChange(row);      // 불러올 때: 쉼표로 적힌 글에서 옵션 줄을 다시 만든다
}

/** 제품명에 따라 손잡이 자동 입력(슬라이딩 > 피닉스바 > 푸쉬). 미해당이면 손잡이 보존. */
function _autoFillHandle(row: PricedRow, product: { name?: string }): void {
  const name = String((product && product.name) || '');
  let handle = '';
  if (name.indexOf('슬라이딩') >= 0) handle = '슬라이딩';
  else if (name.indexOf('피닉스바') >= 0) handle = '피닉스바';
  else if (name.indexOf('푸쉬') >= 0) handle = '푸쉬';
  if (!handle) return;
  const hInput = row.querySelector<TextField>('[data-erp="handle"]');
  if (hInput) setTextControl(hInput, handle);
}

/** 적힌 제품명으로 저장할 제품 번호를 정한다. allowHandleFill 이 참이고 제품이 바뀌었으면 손잡이도 채운다. */
function _resolveProduct(row: PricedRow, allowHandleFill: boolean): void {
  const st = row.__erpPricing;
  if (!st) return;
  const input = row.querySelector<TextField>('[data-erp="product_name"]');
  const name = input ? String(input.value || '').trim() : '';
  const prod = name ? findProductByName(name) : null;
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

function _manualPriceFromRow(row: HTMLElement): number {
  const priceInput = row.querySelector<TextField>('[data-erp="price"]');
  if (!priceInput) return 0;
  const digits = String(priceInput.value || '').replace(/[^0-9]/g, '');
  return digits ? parseInt(digits, 10) : 0;
}

function _bindRow(row: PricedRow): void {
  // 내부 · 옵션 칸을 손으로 고치면 옵션 줄을 다시 읽는다
  row.addEventListener('input', function (e) {
    const t = e.target as Element | null;
    if (!t || !t.matches) return;
    if (t.matches('[data-erp="internal"]')) syncOptionRows(row);
    else if (t.matches('[data-erp="option_detail"]')) onOptionTextChange(row);
  });
  const pInput = row.querySelector('[data-erp="product_name"]');
  if (pInput) {
    // 손으로 적든 창에서 고르든 input 으로 들어온다. 바로 제품을 찾고 손잡이도 채운다
    pInput.addEventListener('input', function () { _resolveProduct(row, true); });
    pInput.addEventListener('change', function () { _resolveProduct(row, true); });
  }
}

function _pricingStateOf(item: SavedItem | undefined): RowPricing {
  const pricing = (item && item.pricing && typeof item.pricing === 'object') ? item.pricing : null;
  return {
    enabled: pricing ? pricing.enabled !== false && !!pricing.product_id : false,
    product_id: pricing ? (pricing.product_id || null) : null,
    option_rows: (pricing && Array.isArray(pricing.option_rows)) ? pricing.option_rows : []
  };
}

// ----- 다른 스크립트가 부르는 것 -----
const ErpSpecCalc = {
  enhanceItemRow: function (row: PricedRow | null, item?: SavedItem) {
    if (!pickerOn() || !isLahomOrderer()) return;
    if (!row || row.dataset.erpCalcEnhanced === '1') return;
    row.dataset.erpCalcEnhanced = '1';
    row.__erpPricing = _pricingStateOf(item);
    enhanceProductField(row);
    enhancePresetFields(row);
    enhanceOptionField(row);
    _bindRow(row);
    ensureCatalog().then(function () {
      _populateRow(row);
    }).catch(function (e) {
      console.warn('[erp-spec-calc] 카탈로그 로드 실패(직접입력만 가능)', e);
    });
  },

  /** 저장할 값 계산 정보를 담는다. 금액은 늘 손으로 적으므로 손 금액 표시를 켜고 계산 값도 적힌 금액이다. */
  collectPricing: function (row: PricedRow | null, obj: { pricing?: unknown }) {
    if (!pickerOn() || !isLahomOrderer()) return;
    const st = row && row.__erpPricing;
    if (!st || !st.enabled || !st.product_id) return; // 옛 품목이나 손으로 적은 품목에는 계산 정보를 붙이지 않는다
    const manualPrice = _manualPriceFromRow(row!); // 상태가 있으니 줄도 있다
    const widthMm = _computeWidthMm(row!);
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

  refreshForOrderer: function (root?: Document) {
    _enhanceExistingRows(root || document);
  }
};

function _enhanceExistingRows(root: Document): void {
  if (!pickerOn()) return;
  const scope = (root && typeof root.querySelectorAll === 'function') ? root : document;
  const rows = scope.querySelectorAll<PricedRow>('#erp-items .erp-item-row');
  rows.forEach(function (row) {
    if (isLahomOrderer() && !row.__erpPricing) {
      ErpSpecCalc.enhanceItemRow(row, {});
    }
  });
}

export function startSpecCalc(): void {
  const page = window as Window & { __erpSpecCalcBound?: boolean };
  if (page.__erpSpecCalcBound) return;
  page.__erpSpecCalcBound = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시

  offer('ErpSpecCalc', ErpSpecCalc, { forOldScripts: true });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { _enhanceExistingRows(document); }); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
    setTimeout(function () { _enhanceExistingRows(document); }, 0);
  }
  document.addEventListener('foms:main-content-swapped', function () { // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
    setTimeout(function () { _enhanceExistingRows(document); }, 0);
  });
}
