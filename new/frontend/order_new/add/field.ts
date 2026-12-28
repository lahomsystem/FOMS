/** 예전 주문 양식의 칸을 찾고, 여러 줄 칸의 높이를 글에 맞춘다. */
export const field = (id: string): HTMLInputElement | null => document.querySelector<HTMLInputElement>(`#${id}`);

export function fitTextHeight(area: HTMLElement | null): void {
  if (!area) return;
  area.style.height = 'auto';
  area.style.height = `${area.scrollHeight}px`;
}
