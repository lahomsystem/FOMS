/** 넘겨 보기 창에 놓인 사진의 배율 · 자리 · 돌린 각도. */
import { pageZoom } from '../../shell/zoom';

const MAX_SCALE = 4;
const TAP_SCALE = 2;
/** 이만큼은 확대로 치지 않는다. */
const NEARLY_ONE = 1.05;

export interface View {
  readonly stage: HTMLElement;
  readonly img: HTMLImageElement;
  scale: number;
  /** 옮긴 만큼. 화면에 보이는 크기로 적는다. */
  tx: number;
  ty: number;
  rotation: number;
  /** 이번 손짓에 두 손가락이 닿은 적이 있는지. */
  pinched: boolean;
}

export function newView(stage: HTMLElement, img: HTMLImageElement): View {
  return { stage, img, scale: 1, tx: 0, ty: 0, rotation: 0, pinched: false };
}

export const isZoomed = (view: View): boolean => view.scale > NEARLY_ONE;

export function applyTransform({ img, scale, tx, ty, rotation }: View): void {
  const zoom = pageZoom();
  img.style.transform = `translate(${tx / zoom}px,${ty / zoom}px) scale(${scale}) rotate(${rotation}deg)`;
}

export function resetTransform(view: View): void {
  Object.assign(view, { scale: 1, tx: 0, ty: 0, rotation: 0 });
  applyTransform(view);
}

export function rotate(view: View): void {
  view.rotation = (view.rotation + 90) % 360;
  applyTransform(view);
}

/** 사진이 화면 밖으로 다 나가지 않게 묶는다. 돌린 사진은 가로와 세로를 바꿔 잰다. */
function clampPan(view: View): void {
  const { img, scale } = view;
  const stage = view.stage.getBoundingClientRect();
  const turned = view.rotation % 180 === 90;
  // offset 은 화면 배율을 곱하기 전 크기라 보이는 크기로 바꾼다.
  const zoom = pageZoom();
  const width = (turned ? img.offsetHeight : img.offsetWidth) * zoom * scale;
  const height = (turned ? img.offsetWidth : img.offsetHeight) * zoom * scale;
  const mostX = Math.max(0, (width - stage.width) / 2);
  const mostY = Math.max(0, (height - stage.height) / 2);
  view.tx = Math.min(mostX, Math.max(-mostX, view.tx));
  view.ty = Math.min(mostY, Math.max(-mostY, view.ty));
}

export function moveTo(view: View, tx: number, ty: number): void {
  view.tx = tx;
  view.ty = ty;
  clampPan(view);
  applyTransform(view);
}

export function scaleBy(view: View, change: number): void {
  view.scale = Math.min(MAX_SCALE, Math.max(1, view.scale + change));
  if (isZoomed(view)) moveTo(view, view.tx, view.ty);
  else moveTo(view, 0, 0);
}

export function toggleDoubleSize(view: View): void {
  view.scale = view.scale > 1 ? 1 : TAP_SCALE;
  if (view.scale === 1) {
    view.tx = 0;
    view.ty = 0;
  }
  applyTransform(view);
}
