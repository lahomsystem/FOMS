/**
 * 품목의 옵션을 단가표에 있는 이름에서 고르게 한다. 협력사에 단가표가 있을 때만 켜지고, 없으면 옵션은 글로 적는 칸 그대로다.
 * 옵션은 꼭 고르거나 "옵션 없음" · "상담 후 정함"을 골라야 저장된다.
 */
import { guardOptions } from './options-guard';
import { drawOptions } from './options-rows';
import { loadOptions } from './options-state';

export { readOptions } from './options-state';

/** 새로 생긴 옵션 칸만 그린다. 이미 그린 칸은 적던 글이 있을 수 있어 건드리지 않는다. */
function drawNew(): void {
  for (const field of document.querySelectorAll('[data-pp-optfield]')) {
    if (!field.querySelector('.pp-optbox')) drawOptions(field);
  }
}

export function bindOptions(): void {
  if (!loadOptions()) return;
  guardOptions();
  drawNew();
  document.querySelector('[data-pp-items]')?.addEventListener('pp:items-changed', drawNew);
}
