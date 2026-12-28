/** 두 손가락으로 벌리고 오므리기. */

export const PINCH_STEP = 0.01;

/** 닿은 손가락이 딱 둘일 때 그 사이 거리. 아니면 null 이다. */
export function fingerGap(touches: TouchList): number | null {
  const [one, other] = Array.from(touches);
  if (touches.length !== 2 || !one || !other) return null;
  return Math.hypot(one.clientX - other.clientX, one.clientY - other.clientY);
}
