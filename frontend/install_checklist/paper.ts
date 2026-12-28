/** 번호의 자리를 재는 도면 종이. 서버의 한도와 같다. */
export const PAPER_W = 1478;
export const PAPER_H = 1040;

export interface Spot { x: number; y: number }

/** 도면 위에 떠 있는 것의 자리. 종이가 얼마나 줄어 보이든 맞도록 백분율로 적는다. */
export function place(element: HTMLElement, { x, y }: Spot): void {
  element.style.left = `${x / PAPER_W * 100}%`;
  element.style.top = `${y / PAPER_H * 100}%`;
}
