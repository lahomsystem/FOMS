/**
 * 펜 끝이 화면에 정말 닿았는지 가린다.
 * 태블릿은 펜이 살짝 떠 있어도 단추가 눌렸다고 하고 필압을 0.02 ~ 0.03 준다. 그래서 단추와 필압을 함께 본다.
 */

import { pen } from '../lib/pen-links';

/** 새 선을 시작하는 필압. 뜬 펜이 주는 값보다 높다. */
export const P_ON = 0.05;
/** 쓰는 중인 선을 이어 가는 필압. 힘이 조금 빠져도 선이 끊기지 않게 낮춘다. */
export const P_KEEP = 0.035;
/** 필압 폭이 좁은 펜도 써지게, 문턱은 그 펜이 준 가장 센 필압의 이만큼을 넘지 않는다. */
const P_PART = 0.3;

/** 펜 끝과, 펜의 지우개 단추나 뒤집은 끝. */
const TIP = 1;
const RUBBER = 32;

const KEY = 'foms_pen_maxp';

function readStrongest(): number {
  try {
    const saved = parseFloat(localStorage.getItem(KEY) ?? '');
    return saved > 0 && saved <= 1 ? saved : 0;
  } catch {
    return 0;
  }
}

/** 지금까지 본 가장 센 필압. 0 이면 아직 필압을 준 적이 없는 펜이라 단추만 본다. */
let strongest = readStrongest();
let kept = strongest;

/** 다음에 열 때 첫 선부터 문턱이 맞게 남긴다. 펜 사건마다 쓰지 않도록 0.05 넘게 늘었을 때만 남긴다. */
function keepStrongest(): void {
  if (strongest - kept < 0.05) return;
  kept = strongest;
  try {
    localStorage.setItem(KEY, String(Math.min(1, strongest)));
  } catch { /* 남기지 못해도 이번에는 본 값으로 쓴다. */ }
}

export const editing = (): boolean => pen()?.editing() ?? false;
export const inking = (): boolean => pen()?.inking() ?? false;

export const strongestPressure = (): number => strongest;

/** 닿았다고 볼 필압. `held` 는 쓰는 중인 선이 있다는 뜻이다. */
export const threshold = (held: boolean): number => Math.min(held ? P_KEEP : P_ON, strongest * P_PART);

/** 펜의 지우개로 온 사건인지. 닿았는지는 `contact` 가 본다. */
export const rub = (event: PointerEvent): boolean => event.pointerType === 'pen' && ((event.buttons & RUBBER) > 0 || event.button === 5);

export function contact(event: PointerEvent, held = false): boolean {
  const { pointerType, buttons, pressure } = event;
  if (pointerType === 'touch') return false;
  if (!(buttons & (pointerType === 'pen' ? TIP | RUBBER : TIP))) return false;
  if (pointerType !== 'pen') return true;
  if (pressure > strongest) {
    strongest = pressure;
    keepStrongest();
  }
  return pressure >= threshold(held);
}
