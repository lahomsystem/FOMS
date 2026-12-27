/** 목록의 견적을 입력 칸에 옮겨 적는다. 그 뒤로는 그 견적을 고친다. */
import { html, setHtml } from '../../shell/html';
import { isSameId, normalizeId } from '../base/ids';
import type { BaseComponent, EstimateItem } from '../base/types';
import { ensureBaseRows, type StoredComponent } from '../form/base-rows';
import { loadNotes, resetNotes } from '../form/notes';
import { loadOptionRows } from '../form/option-rows';
import { calculateEstimate } from '../money/show-current';
import { getEditingEstimateId, getEstimates, setEditingEstimateId, setLoadingEstimate } from '../state';

const LEAVE_EDITING = '현재 수정 중인 견적이 있습니다. 다른 견적을 불러오시겠습니까?\n(현재 수정 내용은 저장되지 않습니다)';

function find(id: unknown): EstimateItem | undefined {
  return getEstimates().find((estimate) => isSameId(estimate.id, id));
}

/** 구성품을 나누어 적기 전에 저장한 견적은 제품 하나짜리로 본다. */
function componentsOf(estimate: EstimateItem & Pick<BaseComponent, 'manualPricing'>): readonly StoredComponent[] {
  const { baseComponents, manualPricing, productId } = estimate;
  if (Array.isArray(baseComponents) && baseComponents.length) return baseComponents;
  const widthMm = estimate.widthMm || 0;
  if (manualPricing) return [{ mode: 'manual', widthMm, manualPricing }];
  return productId ? [{ mode: 'select', widthMm, productId }] : [{ mode: 'select' }];
}

function fillForm(estimate: EstimateItem): void {
  const options = document.getElementById('additionalOptionsContainer')!;
  options.textContent = '';
  resetNotes();
  ensureBaseRows(componentsOf(estimate));
  loadOptionRows(options, estimate.options, { formatPriceOnInput: true });
  loadNotes((estimate.notes || '') as string);
}

function showEditing(): void {
  const add = document.getElementById('addEstimateBtn')!;
  setHtml(add, html`<i class="fas fa-save"></i> 견적 수정 적용`);
  add.style.display = 'block';
  // 휴대폰에서는 입력 칸이 누른 카드 바로 아래로 옮겨 온다.
  if (document.body.classList.contains('wd-builder')) return;
  document.getElementById('baseComponentsContainer')!.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function load(id: unknown): void {
  const editingId = getEditingEstimateId();
  if (editingId && find(editingId) && !confirm(LEAVE_EDITING)) return;
  const wanted = normalizeId(id);
  if (!wanted) {
    console.error('Invalid estimate ID');
    alert('잘못된 견적 ID입니다.');
    return;
  }
  const estimate = find(wanted);
  if (!estimate) {
    console.error('견적을 찾을 수 없습니다.');
    console.error('Requested ID:', wanted);
    console.error('Available IDs:', getEstimates().map((one) => one.id));
    alert(`견적을 찾을 수 없습니다. (ID: ${wanted})`);
    return;
  }
  fillForm(estimate);
  setEditingEstimateId(estimate.id as string);
  showEditing();
  calculateEstimate();
}

export function loadEstimateToInputForm(id: unknown): void {
  setLoadingEstimate(true);
  try {
    load(id);
  } catch (error) {
    console.error('견적을 입력 칸에 옮기지 못했습니다:', error);
    alert(`견적을 불러오는 중 오류가 발생했습니다: ${(error as Error).message || String(error)}`);
  } finally {
    setLoadingEstimate(false);
  }
}
