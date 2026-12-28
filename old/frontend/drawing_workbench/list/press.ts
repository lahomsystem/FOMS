/** 목록에서 주문을 고르고 담당을 바꾸는 단추를 듣는다. 담당 단추는 PC 표와 휴대폰 카드가 함께 쓴다. */
import { ask } from '../../shell/hub';

/** 목록을 열 때마다 스크립트가 새로 돌므로, 누를 때 가장 나중에 내놓은 것을 찾아 부른다. */
function call(name: string, ...given: unknown[]): void {
  ask<(...given: unknown[]) => unknown>(name)?.(...given);
}

/**
 * 고르기 칸 · 담당 바꾸기 · 접힌 글은 줄이나 카드를 누른 것으로 치지 않는다.
 * 문서에서 듣는 다른 것들이 받기 전에 멈춰야 하므로 내려가는 길에서 듣는다.
 */
function onPressInRow(e: Event): void {
  const target = e.target as Element;
  const assign = target.closest<HTMLElement>('[data-dw-assign-order]');
  if (!assign && !target.closest('[data-dw-stay]')) return;
  e.stopPropagation();
  if (!assign) return;
  e.preventDefault();
  call('openSingleAssignModal', Number(assign.dataset.dwAssignOrder));
}

function onPress(e: Event): void {
  const target = e.target as Element;
  if (target.closest('[data-dw-assign-picked]')) call('openBatchAssignModal');
  else if (target.closest('[data-dw-pick-none]')) call('clearAllSelections');
  else if (target.matches('[data-dw-pick-all]')) call('toggleSelectAll', target);
}

function onChange(e: Event): void {
  if ((e.target as Element).matches('[data-dw-pick]')) call('updateBatchBar');
}

export function bindTablePresses(): void {
  document.addEventListener('click', onPressInRow, true); // perf-ok: dashboard-main.ts 의 bindOnce 가 탭마다 한 번만 부른다
  document.addEventListener('click', onPress); // perf-ok: dashboard-main.ts 의 bindOnce 가 탭마다 한 번만 부른다
  document.addEventListener('change', onChange); // perf-ok: dashboard-main.ts 의 bindOnce 가 탭마다 한 번만 부른다
}
