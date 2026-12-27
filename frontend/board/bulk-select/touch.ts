/** 주문 줄을 길게 누르면 고르기를 시작하고, 고르는 동안에는 줄을 누를 때마다 고르거나 뺀다. */
import { CHECKBOX, findGrid, isSelecting, setChecked, stopSelecting, syncSelection } from './selection';
import { isTabletScreen } from './tablet';

const LONG_PRESS_MS = 500;
/** 손가락이 이보다 많이 움직이면 길게 누른 것이 아니라 화면을 민 것이다. */
const MOVE_CANCEL_PX = 10;
const ROW = '#erp-grid tr.erp-main-row[data-order-id]';
/** 줄 안에서 제 할 일이 따로 있는 것. 누르면 그 일을 하게 둔다. */
const CONTROLS = 'a, button, input, select, label, textarea, [role="button"]';

let pressTimer: number | undefined;
let pressX = 0;
let pressY = 0;
/** 길게 누른 손을 떼면 클릭이 따라온다. 방금 고른 줄이 도로 빠지지 않게 그 클릭은 버린다. */
let skipNextClick = false;

/** 고칠 권한이 없는 사람의 줄에는 체크박스가 없다. */
function checkboxOf(row: Element): HTMLInputElement | null {
  return row.querySelector<HTMLInputElement>(CHECKBOX);
}

function findPressedCheckbox(target: Element): HTMLInputElement | null {
  const row = target.closest(ROW);
  if (!row || !findGrid()?.contains(row) || target.closest(CONTROLS)) return null;
  return checkboxOf(row);
}

function selectByLongPress(checkbox: HTMLInputElement): void {
  pressTimer = undefined;
  if (checkbox.checked) syncSelection();
  else setChecked(checkbox, true);
  skipNextClick = true;
}

export function clearPress(): void {
  window.clearTimeout(pressTimer);
  pressTimer = undefined;
}

export function onPress({ target, pointerType, button, clientX, clientY }: PointerEvent): void {
  skipNextClick = false;
  if (!isTabletScreen() || !(target instanceof Element)) return;
  if (pointerType === 'mouse' && button !== 0) return;
  const checkbox = findPressedCheckbox(target);
  if (!checkbox) return;
  clearPress();
  pressX = clientX;
  pressY = clientY;
  pressTimer = window.setTimeout(() => selectByLongPress(checkbox), LONG_PRESS_MS);
}

export function onMove({ clientX, clientY }: PointerEvent): void {
  if (Math.abs(clientX - pressX) > MOVE_CANCEL_PX || Math.abs(clientY - pressY) > MOVE_CANCEL_PX) clearPress();
}

/** 줄을 누르면 옆 창을 여는 스크립트보다 먼저 받아, 고르는 동안에는 옆 창이 열리지 않게 한다. */
export function onClick(event: MouseEvent): void {
  if (!isTabletScreen() || !(event.target instanceof Element)) return;
  const row = event.target.closest(ROW);
  if (!row) return;
  const afterLongPress = skipNextClick;
  skipNextClick = false;
  if (!afterLongPress && (!isSelecting() || event.target.closest(CONTROLS))) return;
  event.preventDefault();
  event.stopPropagation();
  const checkbox = checkboxOf(row);
  if (checkbox && !afterLongPress) setChecked(checkbox, !checkbox.checked);
}

/** 태블릿을 세로로 돌리면 고르기를 그만둔다. */
export function onScreenChange(): void {
  if (!isTabletScreen()) stopSelecting();
}

/** 표가 새로 그려지면 누르던 것은 잊고 고른 것을 다시 센다. */
export function onSwapped(): void {
  clearPress();
  skipNextClick = false;
  syncSelection();
}
