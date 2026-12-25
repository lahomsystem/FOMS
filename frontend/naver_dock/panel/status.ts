/** 몇 줄을 반영했는지와 확인 완료 단추. */

import { allReviewed, blockers, checkedCount, liveRows, shown } from '../dock';
import type { Dock } from '../dock';

/** 확인 완료를 저장하는 중인지. */
export const saving = { done: false };

export function mounts(): HTMLElement[] {
  return Array.from(document.querySelectorAll<HTMLElement>('.erp-naver-dock-mount'));
}

interface DoneState {
  disabled: boolean;
  hint: string;
  label?: string;
}

function doneState(dock: Dock, left: number): DoneState {
  if (allReviewed(dock)) return { disabled: true, hint: '', label: '✓ 확인 완료됨' };
  if (blockers(dock).length) return { disabled: true, hint: '귀속 미정 항목의 본품을 먼저 선택하세요' };
  if (left > 0) return { disabled: true, hint: `${left}건 남음 — 모두 반영하면 활성화` };
  return { disabled: saving.done, hint: '모든 항목 반영됨' };
}

function syncMount(mount: HTMLElement, checked: number, total: number, state: DoneState): void {
  const progress = mount.querySelector('.naver-dock-prog');
  if (progress) progress.textContent = `${checked} / ${total} 반영`;
  const bar = mount.querySelector<HTMLElement>('.naver-dock-pbar i');
  if (bar) bar.style.width = `${total ? (checked / total) * 100 : 0}%`;
  const done = mount.querySelector<HTMLButtonElement>('[data-naver-dock-done]');
  const hint = mount.querySelector('.naver-dock-hint');
  if (!done || !hint) return;
  if (state.label) done.textContent = state.label;
  done.disabled = state.disabled;
  hint.textContent = state.hint;
}

/** 남은 줄 수는 떠 있는 단추와 휴대폰의 '네이버 수집' 표시에 함께 적는다. */
function syncBadges(left: number): void {
  for (const badge of Array.from(document.querySelectorAll('.erp-naver-dock-fab-badge'))) {
    badge.textContent = String(left);
    badge.classList.toggle('d-none', left <= 0);
  }
}

export function syncStatus(): void {
  const { dock } = shown;
  if (!dock) return;
  const total = liveRows(dock).length;
  const checked = checkedCount(dock);
  const state = doneState(dock, total - checked);
  for (const mount of mounts()) syncMount(mount, checked, total, state);
  syncBadges(total - checked);
}

/** 바뀐 줄만 고친다. 창을 다시 그리면 목록이 맨 위로 올라가고 누르던 칸을 놓친다. */
export function applyRowChecked(linkId: string | number, checked: boolean): void {
  for (const node of Array.from(document.querySelectorAll(`[data-naver-dock-row="${linkId}"]`))) {
    node.classList.toggle('is-checked', checked);
    const box = node.querySelector<HTMLInputElement>('[data-naver-dock-check]');
    if (box && box.checked !== checked) box.checked = checked;
  }
}
