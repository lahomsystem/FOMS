/** 선의 모양. 쓰는 동안의 캔버스 · 뗀 뒤의 SVG · 저장하는 그림이 모두 이 곡선을 쓴다. */
import type { Point } from './types';

/** M 은 옮기기, Q 는 `first` 로 휘어 `end` 까지, L 은 곧은 선이다. */
type Put = (step: 'M' | 'Q' | 'L', first: Point, end?: Point) => void;

export const middle = (a: Point, b: Point): Point => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];

const hundredth = (value: number): number => Math.round(value * 100) / 100;

/** 이어 적은 값에서 `index` 번째 점. */
export const pointOf = (points: number[], index: number): Point => [points[2 * index] as number, points[2 * index + 1] as number];

/** 점이 휘는 자리가 되고 두 점의 가운데가 이음새가 된다. `from` 번째 조각부터 잇고, `toEnd` 면 마지막 점까지 간다. */
export function curve(count: number, at: (index: number) => Point, from: number, toEnd: boolean, put: Put): void {
  put('M', from > 1 ? middle(at(from - 1), at(from)) : at(0));
  for (let index = from; index < count - 1; index += 1) {
    const bend = at(index);
    put('Q', bend, middle(bend, at(index + 1)));
  }
  if (toEnd && count > 1) put('L', at(count - 1));
}

export function onCanvas(paper: CanvasRenderingContext2D): Put {
  return (step, first, end) => {
    if (end) paper.quadraticCurveTo(first[0], first[1], end[0], end[1]);
    else if (step === 'M') paper.moveTo(first[0], first[1]);
    else paper.lineTo(first[0], first[1]);
  };
}

/** 기록 하나를 통째로 잇는다. 캔버스를 주면 거기에 잇고, 아니면 SVG path 의 `d` 를 돌려준다. */
export function trace(points: number[], scale: number, paper?: CanvasRenderingContext2D): string {
  const steps: string[] = [];
  const write: Put = (step, first, end) => {
    steps.push(`${step} ${(end ? [...first, ...end] : first).map(hundredth).join(' ')}`);
  };
  const at = (index: number): Point => {
    const [x, y] = pointOf(points, index);
    return [x * scale, y * scale];
  };
  curve(points.length >> 1, at, 1, true, paper ? onCanvas(paper) : write);
  return steps.join(' ');
}
