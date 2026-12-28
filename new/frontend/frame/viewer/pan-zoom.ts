/** 키우고 옮기기. 마우스 휠과 끌기도 여기서 듣는다. */
import { pageZoom } from '../../shell/zoom';
import { gesture, parts, resetScale, shown } from './state';

/** 화면의 한 점. 눈에 보이는 px 이다. */
export interface Point {
  x: number;
  y: number;
}

export const pointOf = (spot: { clientX: number; clientY: number }): Point => ({ x: spot.clientX, y: spot.clientY });

const between = (low: number, value: number, high: number): number => Math.max(low, Math.min(high, value));

export const withinScale = (scale: number): number => between(1, scale, 5);

export function draw(): void {
  const zoom = pageZoom();
  parts().image.style.transform = `translate(${shown.x / zoom}px, ${shown.y / zoom}px) scale(${shown.scale})`;
}

/** 손짓하는 동안에는 부드럽게 따라오는 효과를 꺼야 사진이 손가락에 붙어 다닌다. */
export function followFinger(on: boolean): void {
  parts().image.style.transition = on ? 'none' : '';
}

/** 부드럽게 바꾸고 나서 그 효과를 지운다. 그사이 새 손짓이 시작됐으면 그 손짓이 적은 값을 건드리지 않는다. */
export function moveSmoothly(transition: string, clearAfter: number): void {
  parts().image.style.transition = transition;
  setTimeout(() => {
    if (!gesture.pinching && !gesture.panning) followFinger(false);
  }, clearAfter);
}

export function fromCenter(point: Point): Point {
  const stage = parts().stage.getBoundingClientRect();
  return { x: point.x - (stage.left + stage.width / 2), y: point.y - (stage.top + stage.height / 2) };
}

/** 사진이 창 밖으로 완전히 나가지 않게 옮긴 거리를 줄인다. */
export function keepInside(): void {
  if (shown.scale <= 1) {
    resetScale();
    return;
  }
  const { image, stage } = parts();
  const room = stage.getBoundingClientRect();
  // 부드럽게 커지는 동안 잰 크기는 아직 옛 배율이라, 놓인 크기에 배율을 곱한다.
  const real = pageZoom() * shown.scale;
  const width = image.offsetWidth ? image.offsetWidth * real : image.getBoundingClientRect().width;
  const height = image.offsetHeight ? image.offsetHeight * real : image.getBoundingClientRect().height;
  const farX = Math.max(0, (width - room.width) / 2);
  const farY = Math.max(0, (height - room.height) / 2);
  shown.x = between(-farX, shown.x, farX);
  shown.y = between(-farY, shown.y, farY);
}

/** 짚은 점이 제자리에 있게 키우거나 줄인다. */
export function zoomAt(point: Point, wanted: number): void {
  const scale = withinScale(wanted);
  const focal = fromCenter(point);
  const ratio = scale / shown.scale;
  shown.x = focal.x - ratio * (focal.x - shown.x);
  shown.y = focal.y - ratio * (focal.y - shown.y);
  shown.scale = scale;
  if (scale <= 1.01) resetScale();
  else keepInside();
  draw();
}

function onWheel(event: WheelEvent): void {
  event.preventDefault();
  zoomAt(pointOf(event), shown.scale * (event.deltaY > 0 ? 0.9 : 1.1));
}

/** 끌기 시작한 자리와 그때의 사진 자리 */
const grabbed = { x: 0, y: 0, shownX: 0, shownY: 0 };

/** 짚은 자리를 기억한다. 마우스와 손가락이 함께 쓴다. */
export function grab(at: Point): void {
  Object.assign(grabbed, { ...at, shownX: shown.x, shownY: shown.y });
}

/** 짚은 자리에서 움직인 만큼 사진을 옮긴다. */
export function dragTo(at: Point): void {
  shown.x = grabbed.shownX + (at.x - grabbed.x);
  shown.y = grabbed.shownY + (at.y - grabbed.y);
  keepInside();
  draw();
}

function onMouseDown(event: MouseEvent): void {
  event.preventDefault();
  gesture.dragging = true;
  grab(pointOf(event));
  parts().image.style.cursor = 'grabbing';
}

function onMouseMove(event: MouseEvent): void {
  if (!gesture.dragging) return;
  event.preventDefault();
  dragTo(pointOf(event));
}

function onMouseUp(): void {
  gesture.dragging = false;
  parts().image.style.cursor = 'grab';
}

/** 끌다가 사진 밖으로 나가도 이어지도록 움직임은 window 에서 듣는다. */
export function listenForMouse(): void {
  window.addEventListener('mousemove', onMouseMove);
  window.addEventListener('mouseup', onMouseUp);
}

export function listenOnImage(image: HTMLImageElement): void {
  image.addEventListener('wheel', onWheel, { passive: false });
  image.addEventListener('mousedown', onMouseDown);
}
