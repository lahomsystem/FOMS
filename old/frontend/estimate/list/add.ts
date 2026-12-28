/** '견적 추가' 단추. 목록의 견적을 고치는 중이면 그 견적을 바꿔 넣는다. */
import { html, setHtml } from '../../shell/html';
import { generateEstimateId, isSameId, normalizeId } from '../base/ids';
import { numberOrZero } from '../base/numbers';
import type { BaseComponent, EstimateItem } from '../base/types';
import { collectCurrentEstimate, isWaitingForProducts } from '../money/show-current';
import { getEditingEstimateId, getEstimates, setEditingEstimateId } from '../state';
import { renderEstimatesList } from './render';
import { resetFormKeepCustomer } from './reset-form';

function isSameComponent(before: BaseComponent | null, after: BaseComponent | null | undefined): boolean {
  return (before?.productId || null) === (after?.productId || null)
    && before?.mode === after?.mode
    && numberOrZero(before?.widthMm) === numberOrZero(after?.widthMm)
    && String(before?.widthInput || '').trim() === String(after?.widthInput || '').trim();
}

function isSameMakeup(before: EstimateItem, after: EstimateItem): boolean {
  const [old, next] = [before, after].map(({ baseComponents }) => (Array.isArray(baseComponents) ? baseComponents : []));
  return old!.length === next!.length && old!.every((component, i) => isSameComponent(component, next![i]));
}

/** 고친 견적을 제자리에 넣는다. 제품이나 가로가 바뀌면 직원이 고쳐 둔 이름을 버리고 새로 지은 이름을 쓴다. */
export function updateExistingEstimate(estimates: EstimateItem[], index: number, next: EstimateItem): void {
  const before = estimates[index]!;
  const keptName = isSameMakeup(before, next) ? before.displayName : '';
  estimates[index] = { ...next, id: before.id, displayName: keptName || next.displayName };
}

/** 고치던 견적이 그사이 목록에서 사라졌으면 false. */
function put(estimate: EstimateItem): boolean {
  const estimates = getEstimates();
  const editingId = normalizeId(getEditingEstimateId());
  if (!editingId) {
    estimates.push({ ...estimate, id: generateEstimateId() });
    return true;
  }
  const index = estimates.findIndex(({ id }) => isSameId(id, editingId));
  if (index < 0) return false;
  updateExistingEstimate(estimates, index, estimate);
  setEditingEstimateId(null);
  setHtml(document.getElementById('addEstimateBtn')!, html`<i class="fas fa-plus"></i> 견적 추가`);
  return true;
}

function addEstimate(): void {
  const estimate = collectCurrentEstimate();
  if (!estimate) {
    alert(isWaitingForProducts()
      ? '제품 목록을 아직 불러오지 못했습니다. 잠시 뒤에 다시 누르거나 화면을 새로 고쳐 주세요.'
      : '견적 정보를 입력해주세요.');
  } else if (put(estimate)) {
    renderEstimatesList();
    resetFormKeepCustomer();
  } else {
    alert('수정할 견적을 찾을 수 없습니다.');
  }
}

export function startAddButton(): void {
  document.getElementById('addEstimateBtn')?.addEventListener('click', () => {
    addEstimate();
    if (getEstimates().length) document.getElementById('saveEstimateBtn')!.style.display = 'block';
  });
}
