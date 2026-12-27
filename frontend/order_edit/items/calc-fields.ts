/** 품목 줄 칸 옆에 ▾ 단추를 붙이고, 누르면 고르는 창을 연다. */
import { ask } from '../../shell/hub';
import {
  FIELD_LABELS,
  INTERNAL_CATEGORY,
  PRESET_FIELDS,
  ensureCatalog,
  productNames,
} from './catalog';
import type { OptionEntry } from './catalog';
import {
  applyCategoryOptionSelection,
  applyOptionSelection,
  buildCategoryOptionGroups,
  buildOptionGroups,
  currentCategoryOptionKeys,
  currentOptionKeys,
  presetNames,
  singleItems,
} from './options';
import type { PricedRow, TextField } from './options';
import type { PickManyOptions } from './pick-many';
import type { PickOneOptions } from './pick-one';

interface SpecPicker {
  openSingle: (options: PickOneOptions) => void;
  // 여러 개 고르는 창은 anchor 를 쓰지 않지만 옵션 칸에서는 함께 넘긴다.
  openMulti: (options: PickManyOptions & { anchor?: HTMLElement }) => void;
}

const specPicker = (): SpecPicker | null => ask<SpecPicker>('ErpSpecPicker');

export function setTextControl(ctrl: TextField | null, value: string | number): void {
  if (!ctrl) return;
  ctrl.value = String(value);
  ctrl.dispatchEvent(new Event('input', { bubbles: true }));
}

// ----- ▾ 단추 붙이기 -----
/**
 * 원래 입력 칸은 그대로 두고 오른쪽 위에 ▾ 단추를 붙인다.
 * 칸을 .erp-calc-field 로 감싸므로 글이 늘어 칸이 커져도 단추 자리는 그대로다.
 */
function _attachTrigger(control: TextField | null, label: string, onOpen: (anchor: HTMLElement) => void): void {
  if (!control || control.dataset.erpCalcTrigger === '1') return;
  control.dataset.erpCalcTrigger = '1';
  control.classList.add('erp-calc-has-trigger');
  const wrap = document.createElement('div');
  wrap.className = 'erp-calc-field';
  control.parentNode!.insertBefore(wrap, control); // 줄 안에서 찾은 칸이라 부모가 있다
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

export function enhanceProductField(row: PricedRow): void {
  const input = row.querySelector<TextField>('[data-erp="product_name"]'); // 제품명은 항상 input
  if (input) _attachTrigger(input, '제품명', function (anchor) { _openProductPicker(row, anchor); });
}

export function enhancePresetFields(row: PricedRow): void {
  PRESET_FIELDS.forEach(function (field) {
    const ctrl = row.querySelector<TextField>('[data-erp="' + field + '"]');
    if (ctrl) _attachTrigger(ctrl, FIELD_LABELS[field as keyof typeof FIELD_LABELS] || field, function (anchor) { _openPresetPicker(row, field, anchor); });
  });
}

export function enhanceOptionField(row: PricedRow): void {
  const ctrl = row.querySelector<TextField>('[data-erp="option_detail"]');
  if (ctrl) _attachTrigger(ctrl, '옵션', function (anchor) { _openOptionPicker(row, anchor); });
}

// ----- 고르는 창 열기(목록을 다 받은 뒤 연다) -----
function _openProductPicker(row: PricedRow, anchor: HTMLElement): void {
  if (!specPicker()) return;
  ensureCatalog().then(function () {
    const input = row.querySelector<TextField>('[data-erp="product_name"]');
    specPicker()!.openSingle({
      title: '제품 선택',
      anchor: anchor,
      current: input ? input.value : '',
      topItems: singleItems(productNames || []),
      onPick: function (value) { setTextControl(input, value); } // 칸의 input 듣기가 제품을 찾고 손잡이를 채운다
    });
  });
}

function _openPresetPicker(row: PricedRow, field: string, anchor: HTMLElement): void {
  if (!specPicker()) return;
  ensureCatalog().then(function () {
    const ctrl = row.querySelector<TextField>('[data-erp="' + field + '"]');
    if (field === 'internal') {
      specPicker()!.openMulti({
        title: '내부 선택',
        groups: buildCategoryOptionGroups(INTERNAL_CATEGORY),
        selectedKeys: currentCategoryOptionKeys(ctrl, INTERNAL_CATEGORY),
        onConfirm: function (payloads) { applyCategoryOptionSelection(row, ctrl, INTERNAL_CATEGORY, payloads as OptionEntry[]); }
      });
      return;
    }
    const values = presetNames(field);
    specPicker()!.openSingle({
      title: (FIELD_LABELS[field as keyof typeof FIELD_LABELS] || field) + ' 선택',
      anchor: anchor,
      current: ctrl ? ctrl.value : '',
      topItems: singleItems(values),
      onPick: function (value) { setTextControl(ctrl, value); }
    });
  });
}

function _openOptionPicker(row: PricedRow, anchor: HTMLElement): void {
  if (!specPicker()) return;
  ensureCatalog().then(function () {
    const ctrl = row.querySelector<TextField>('[data-erp="option_detail"]');
    specPicker()!.openMulti({
      title: '옵션 선택',
      anchor: anchor,
      groups: buildOptionGroups(),
      selectedKeys: currentOptionKeys(ctrl),
      onConfirm: function (payloads) { applyOptionSelection(row, ctrl, payloads as OptionEntry[]); }
    });
  });
}
