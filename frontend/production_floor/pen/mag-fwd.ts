/** 도면으로 넘긴 화살표 · 화이트 네모 · 텍스트를 돋보기 칸에서도 보이게 한다. */
import { svgNode } from './ink-draw';
import type { Magnifier } from './mag-view';
import type { InkObject } from './types';

/** 긋는 중인 모양을 칸의 맨 위에 그린다. 주지 않으면 지운다. */
function drawWet(mag: Magnifier, shape: InkObject | null): void {
  const layer = mag.wetShape ??= svgNode('g', {});
  if (layer.firstChild) layer.textContent = '';
  if (!shape) return;
  if (layer.parentNode !== mag.paper) mag.paper.appendChild(layer);
  // 아직 기록에 들어가지 않은 것이라 번호가 없다.
  layer.appendChild(mag.inside.draw(shape, -1));
}

/** 글 칸이 돋보기 칸의 오른쪽을 넘으면 왼쪽으로 민다. 화면에 보이는 크기와 CSS 크기가 달라 글 칸의 너비로 견준다. */
function keepInside({ viewer, box }: Magnifier): void {
  const field = viewer.querySelector<HTMLElement>('[data-pp-ptext]');
  if (!field || field.hidden) return;
  const { right, width } = field.getBoundingClientRect();
  const over = right - box.getBoundingClientRect().right + 8;
  if (!(width > 0) || over <= 0) return;
  const left = parseFloat(field.style.left) || 0;
  field.style.left = `${Math.max(8, left - (over * (field.offsetWidth || width)) / width)}px`;
}

/** 칸에서 받은 사건을 도면으로 넘긴 바로 뒤에 부른다. `id` 는 넘길 때 쓴 펜 번호다. */
export function afterForward(mag: Magnifier, event: PointerEvent, type: string, id: number): void {
  const { active } = mag.s;
  const mine = active?.id === id ? active : null;
  const shape = mine?.obj;
  drawWet(mag, shape && shape.type !== 'pen' ? shape : null);
  if (mine?.tool === 'text' && type === 'pointerdown') {
    // 글 칸을 도면이 아니라 칸에서 짚은 자리에 띄운다.
    mine.x = event.clientX;
    mine.y = event.clientY;
  }
  if (type === 'pointerup') keepInside(mag);
}
