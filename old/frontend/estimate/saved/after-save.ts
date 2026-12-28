/** 저장한 뒤 새 견적을 적을 수 있게 화면을 비우고, 목록에서 방금 저장한 견적을 잠깐 짚어 준다. */
import type { Id } from '../base/types';
import { renderEstimatesList } from '../list/render';
import { resetFormToNew } from '../list/reset-form';
import { setEstimates } from '../state';
import { loadSidebarEstimates } from './sidebar';

const MARK_MS = 3000;
const JUST_SAVED = 'saved-estimate-row--just-saved';

const wait = (ms: number): Promise<void> => new Promise((done) => setTimeout(done, ms));

/** 새로 고쳤을 때 방금 끝낸 견적이 다시 열리지 않게 한다. */
function forgetEstimateInUrl(): void {
  const url = new URL(window.location.href);
  if (!url.searchParams.has('estimate_id')) return;
  url.searchParams.delete('estimate_id');
  window.history.replaceState({}, '', url.pathname + url.search + url.hash);
}

function markSavedRow(savedId: Id): void {
  const row = document.querySelector(`#savedEstimatesList .saved-estimate-row[data-estimate-id="${savedId}"]`);
  if (!row) return;
  const badge = document.createElement('span');
  badge.className = 'badge bg-success ms-1 saved-estimate-badge';
  badge.textContent = '저장 완료';
  row.classList.add('saved-estimate-row--fading', JUST_SAVED);
  row.querySelector('.saved-estimate-customer-name')?.append(badge);
  setTimeout(() => {
    row.classList.remove(JUST_SAVED);
    badge.remove();
  }, MARK_MS);
}

async function showList(savedId: Id | null): Promise<void> {
  await wait(50);
  renderEstimatesList();
  await wait(200);
  await loadSidebarEstimates();
  if (savedId) markSavedRow(savedId);
}

export function refreshAfterSave(savedId: Id | null): void {
  setEstimates([]);
  resetFormToNew();
  forgetEstimateInUrl();
  void showList(savedId);
}
