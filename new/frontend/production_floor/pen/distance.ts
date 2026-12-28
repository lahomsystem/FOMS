/** 기록 좌표에서 거리를 잰다. */

export const between = (x: number, y: number, toX: number, toY: number): number => Math.sqrt((x - toX) ** 2 + (y - toY) ** 2);

/** 점에서 네모까지. 네모 안이면 0 이다. */
export function toBox(x: number, y: number, left: number, top: number, right: number, bottom: number): number {
  return between(x, y, Math.max(left, Math.min(right, x)), Math.max(top, Math.min(bottom, y)));
}

/** 점에서 선분까지. */
export function toSegment(x: number, y: number, fromX: number, fromY: number, endX: number, endY: number): number {
  const dx = endX - fromX;
  const dy = endY - fromY;
  const length = dx * dx + dy * dy;
  const along = length ? Math.max(0, Math.min(1, ((x - fromX) * dx + (y - fromY) * dy) / length)) : 0;
  return between(x, y, fromX + along * dx, fromY + along * dy);
}
