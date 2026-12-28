/**
 * 크게 보기의 그림을 그 자리에서 키우고 옮긴다.
 * 잰 자리와 손가락 자리는 보이는 크기이고, CSS 에 적을 때만 화면 크기 배율로 나눈다.
 */

import { pageZoom } from '../../shell/zoom';
import { pen, penTouch } from '../lib/pen-links';
import { inViewer, picture, viewer } from './viewer-state';

const MAX = 5;
const TAP_ZOOM = 2.5;
/** 이만큼은 키우지 않은 것으로 본다. */
export const NEARLY_ONE = 1.05;

export const stage = inViewer('[data-pp-v-zoom]');
/** 손가락 둘을 벌리기 어려운 장갑 낀 손을 위한 단추. */
export const bigButton = inViewer('[data-pp-v-big]');

export interface Point {
  x: number;
  y: number;
}

/** 지금 배율과, 그림 가운데가 칸 가운데에서 옮겨 간 거리. */
export const at = { scale: 1, tx: 0, ty: 0 };

/** 키우지 않았을 때의 그림 크기. 칸 크기가 바뀌면 다시 잰다. */
let base: { width: number; height: number } | null = null;

export const limit = (scale: number): number => Math.max(1, Math.min(MAX, scale));

/** 펜이나 손날이 닿아 있어 손짓으로 보지 않을 때. 손날은 사건마다 물어야 손을 뗀 때를 안다. */
export function isPenHand(event?: Event): boolean {
  const palm = !!penTouch()?.refuse(event);
  return palm || !!pen()?.inking?.();
}

/** 그림이 떠 있을 때만 손짓을 받는다. */
export function usable(event?: Event): boolean {
  if (isPenHand(event) || viewer?.hidden) return false;
  return !picture.hidden && !!picture.getAttribute('src') && !stage.classList.contains('is-broken');
}

export function apply(smooth: boolean): void {
  const zoomed = at.scale > 1;
  const page = pageZoom();
  stage.classList.toggle('is-anim', smooth);
  stage.classList.toggle('is-zoomed', zoomed);
  picture.style.transform = zoomed ? `translate(${at.tx / page}px, ${at.ty / page}px) scale(${at.scale})` : '';
  // 펜으로 쓴 글씨도 그림과 함께 움직인다.
  const ink = stage.querySelector<SVGElement>('[data-pp-ink]');
  if (ink) ink.style.transform = picture.style.transform;
  if (!bigButton) return;
  bigButton.setAttribute('aria-pressed', String(zoomed));
  bigButton.textContent = zoomed ? '원래대로' : '크게';
}

/** 움직이는 중이면 끝 자리로 멈춘 뒤 잰다. 잰 크기에는 배율이 붙어 있다. */
export function measure(): { width: number; height: number } {
  stage.classList.remove('is-anim');
  const { width, height } = picture.getBoundingClientRect();
  base = { width: width / at.scale, height: height / at.scale };
  return base;
}

/** 그림 가장자리가 칸 안쪽으로 들어오지 않게 막는다. */
export function clamp(): void {
  if (at.scale <= 1) return backToOne();
  const { width, height } = base ?? measure();
  const box = stage.getBoundingClientRect();
  const x = Math.max(0, (width * at.scale - box.width) / 2);
  const y = Math.max(0, (height * at.scale - box.height) / 2);
  at.tx = Math.max(-x, Math.min(x, at.tx));
  at.ty = Math.max(-y, Math.min(y, at.ty));
}

export function backToOne(): void {
  Object.assign(at, { scale: 1, tx: 0, ty: 0 });
}

/** 칸 가운데에서 잰 자리. */
export function fromCenter({ x, y }: Point): Point {
  const box = stage.getBoundingClientRect();
  return { x: x - (box.left + box.width / 2), y: y - (box.top + box.height / 2) };
}

/** `point` 아래에 있던 곳이 그 자리에 머물게 키운다. */
export function zoomTo(wanted: number, point: Point, smooth: boolean): void {
  const next = limit(wanted);
  if (!base) measure();
  const { x, y } = fromCenter(point);
  const ratio = next / at.scale;
  at.tx = x - ratio * (x - at.tx);
  at.ty = y - ratio * (y - at.ty);
  at.scale = next <= 1.01 ? 1 : next;
  clamp();
  apply(smooth);
}

/** 키웠으면 되돌리고, 아니면 `point` 를 기준으로 키운다. */
export function toggleAt(point: Point): void {
  zoomTo(at.scale > NEARLY_ONE ? 1 : TAP_ZOOM, point, true);
}

/** 도면 제목과 치수가 왼쪽 위에 있어 [크게]는 그쪽을 기준으로 키운다. */
export function pressBig(): void {
  if (!usable()) return;
  const { left, top } = picture.getBoundingClientRect();
  toggleAt({ x: left, y: top });
}

export function forgetSize(): void {
  base = null;
}

/** 창 크기나 단추 줄이 바뀐 뒤 다시 재고, 키운 그림을 칸 안으로 맞춘다. */
export function refit(): void {
  forgetSize();
  if (at.scale <= 1 || !usable()) return;
  measure();
  clamp();
  apply(false);
}
