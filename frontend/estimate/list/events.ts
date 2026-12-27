/** 견적 목록에서 누른 것. 카드의 단추 넷과 카드 바탕을 가려 듣는다. */
import { hear } from '../base/leaving';
import { html, setHtml } from '../../shell/html';
import { generateEstimateId, isSameId } from '../base/ids';
import type { EstimateItem } from '../base/types';
import { getEditingEstimateId, getEstimates, isLoadingEstimate, setEditingEstimateId, setEstimates } from '../state';
import { displayNameOf } from './card';
import { loadEstimateToInputForm } from './load-to-form';
import { openRenameWindow } from './rename';
import { renderEstimatesList } from './render';

const REALLY_DELETE = '이 견적을 삭제하시겠습니까?\n\n⚠️ 삭제된 견적은 복구할 수 없습니다.';

function indexOf(id: string): number {
  return getEstimates().findIndex((estimate) => isSameId(estimate.id, id));
}

function renameEstimate(id: string): void {
  const index = indexOf(id);
  if (index >= 0) openRenameWindow(index);
}

/** 베낀 견적은 바로 뒤에 둔다. */
function copyEstimate(id: string): void {
  const index = indexOf(id);
  const original = getEstimates()[index];
  if (!original) return;
  const copied = JSON.parse(JSON.stringify(original)) as EstimateItem;
  copied.id = generateEstimateId();
  copied.displayName = `${displayNameOf(copied)} (복사)`;
  getEstimates().splice(index + 1, 0, copied);
  renderEstimatesList();
}

function deleteEstimate(id: string): void {
  if (!confirm(REALLY_DELETE)) return;
  setEstimates(getEstimates().filter((estimate) => !isSameId(estimate.id, id)));
  if (isSameId(getEditingEstimateId(), id)) {
    setEditingEstimateId(null);
    setHtml(document.getElementById('addEstimateBtn')!, html`<i class="fas fa-plus"></i> 견적 추가`);
  }
  renderEstimatesList();
}

const ACTIONS: readonly [selector: string, act: (id: string) => void][] = [
  ['.edit-estimate-btn', loadEstimateToInputForm],
  ['.edit-estimate-name-btn', renameEstimate],
  ['.copy-estimate-btn', copyEstimate],
  ['.delete-estimate-btn', deleteEstimate],
  ['.card[data-estimate-id]', loadEstimateToInputForm],
];

function onClick({ target }: MouseEvent): void {
  if (!(target instanceof Element) || !document.getElementById('estimatesListContainer')?.contains(target)) return;
  if (isLoadingEstimate()) return;
  for (const [selector, act] of ACTIONS) {
    const pressed = target.closest<HTMLElement>(selector);
    if (!pressed) continue;
    act(pressed.dataset.estimateId!);
    return;
  }
}

/** 문서에서 듣는다. 휴대폰 화면은 목록을 다른 자리로 옮기고, 카드를 누르면 목록에서 먼저 받아 여기까지 오지 않게 한다. */
export function startListEvents(): void {
  hear(document, 'click', onClick);
}
