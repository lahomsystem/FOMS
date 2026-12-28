/** 탭마다 따로 정하는 글자 크기. 첫 그림 전에 붙이는 일과 탭마다 다른 저장 열쇠는 머리의 줄 안 스크립트가 맡는다. */
import { page } from './page';
import { onPercentPress, savePercent, showPercent } from './percent-control';
import { whenRead } from './ready';

const NAME = 'data-foms-fs';
const STEPS = [0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5];
const root = document.documentElement;

function current(): number {
  const scale = parseFloat(root.getAttribute(NAME) || '');
  return STEPS.includes(scale) ? scale : 1;
}

function render(): void {
  const scale = current();
  const index = STEPS.indexOf(scale);
  showPercent(NAME, { percent: Math.round(scale * 100), atLeast: index <= 0, atMost: index >= STEPS.length - 1 });
}

/** 저장한 값을 다시 붙인다. 주소를 넘기면 그 탭의 값을 붙인다. */
function reapply(href?: string): void {
  if (typeof page.fomsApplyFs === 'function') page.fomsApplyFs(href);
  render();
}

function change(steps: number | null): void {
  const index = steps === null ? STEPS.indexOf(1) : STEPS.indexOf(current()) + steps;
  // 조각에 숫자가 아닌 칸 수가 적혀 있으면 어느 단계도 아니므로 100% 로 돌린다.
  const next = STEPS[Math.max(0, Math.min(STEPS.length - 1, index))] ?? 1;
  savePercent(root.getAttribute('data-foms-fs-key'), next, 1);
  reapply();
}

export function startFontScale(): void {
  onPercentPress(NAME, change);
  // 업무 탭을 옮기면 본문만 바뀌므로 새 탭의 값으로 다시 붙인다.
  document.addEventListener('foms:main-content-swapped', (event) => {
    reapply((event as CustomEvent<{ url?: string } | null>).detail?.url || undefined);
  });
  window.addEventListener('popstate', () => reapply());
  whenRead(render);
}
