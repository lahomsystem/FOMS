/** 견적을 고치는 동안에는 '완료'를 누르기 전에도 그 견적 카드가 옵션 · 비고를 따라간다. */
import { hear } from '../base/leaving';
import { updateExistingEstimate } from '../list/add';
import { refreshEstimateCard } from '../list/render';
import { collectCurrentEstimate } from '../money/show-current';
import { getEditingEstimateId, getEstimates, onProductsChange } from '../state';

const WAIT = 150;
const LISTS = ['additionalOptionsContainer', 'notesContainer'];

let timer: ReturnType<typeof setTimeout> | null = null;

export function syncEditingCard(): void {
  const id = getEditingEstimateId();
  if (!id) return;
  const estimate = collectCurrentEstimate();
  if (!estimate) return;
  const estimates = getEstimates();
  const index = estimates.findIndex((item) => String(item.id) === String(id));
  if (index === -1) return;
  updateExistingEstimate(estimates, index, estimate);
  refreshEstimateCard(id);
}

function schedule(): void {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => {
    timer = null;
    syncEditingCard();
  }, WAIT);
}

function onFormChange(event: Event): void {
  const target = event.target as Partial<Element> | null;
  if (LISTS.some((id) => target?.closest?.(`#${id}`))) schedule();
}

export function startCardSync(): void {
  // 줄은 그때그때 생기므로 문서에서 듣는다. 잡는 차례에 들어 입력 칸 코드가 막아도 놓치지 않는다.
  hear(document, 'input', onFormChange, { capture: true });
  hear(document, 'change', onFormChange, { capture: true });
  // 제품 목록이 오기 전에는 카드를 셈하지 않으므로, 목록이 오면 그사이 고친 것까지 맞춘다.
  onProductsChange(schedule);
  // 줄을 넣고 빼는 것은 목록의 바로 아래 자식만 바뀐다.
  for (const id of LISTS) {
    const list = document.getElementById(id);
    if (list) new MutationObserver(schedule).observe(list, { childList: true });
  }
}
