/** 목록의 담당자 단추를 누르면 그 주문의 담당을 정하는 창을 연다. */
import { ask } from '../../shell/hub';

const BUTTON = '[data-dw-assign-order]';

type OpenAssign = (orderId: number) => void;

/** 단추가 든 카드나 줄도 누르면 상세 화면으로 간다. 거기까지 닿기 전에 여기서 멈춘다. */
function onClick(e: Event): void {
  const button = (e.target as Element).closest<HTMLElement>(BUTTON);
  if (!button) return;
  e.preventDefault();
  e.stopPropagation();
  // 목록을 다시 열면 창을 여는 함수도 새것으로 바뀌므로 누를 때마다 찾는다.
  ask<OpenAssign>('openSingleAssignModal')?.(Number(button.dataset.dwAssignOrder));
}

/** 카드보다 먼저 들으려고 내려오는 길에 듣는다. */
export function bindAssignButtons(): void {
  document.addEventListener('click', onClick, true);
}
