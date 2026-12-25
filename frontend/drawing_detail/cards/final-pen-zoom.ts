/**
 * 확정 도면 펜 화면에서 그림의 배율과 자리.
 *
 * 1배에서 5배까지 키운다. 쓰는 층은 그림과 똑같이 움직이고, [100%] 단추에 지금 배율이 보인다.
 * 잰 자리는 화면에 보이는 크기라서, CSS 에 적을 때만 직원이 정한 화면 크기 배율로 나눈다.
 */
import { pageZoom } from '../../shell/zoom';

export interface Target {
  viewer: Element;
  host: HTMLElement;
  stage: HTMLElement;
  img: HTMLImageElement;
}

export interface Point {
  clientX: number;
  clientY: number;
}

export type Mode = '' | 'pinch' | 'pan' | 'drag';

type WithWriting = Window & {
  FomsPen?: { inking?: () => boolean };
  FomsPenTouch?: { refuse(event?: Event): boolean };
};

const MAX = 5;
/** 이보다 작으면 키우지 않은 것으로 본다. */
export const NEARLY_ONE = 1.05;

export const s = {
  /** 지금 손짓을 받는 펜 화면. */
  at: null as Target | null,
  scale: 1,
  tx: 0,
  ty: 0,
  /** 1배일 때 그림 크기. 다시 재야 하면 null 이다. */
  base: null as { w: number; h: number } | null,
  mode: '' as Mode,
  /** 두 손가락을 댄 때의 거리 · 배율 · 가운데 · 자리. */
  pinch: { distance: 0, scale: 1, x: 0, y: 0, tx: 0, ty: 0 },
  /** 끌기 시작한 자리. */
  pan: { x: 0, y: 0, tx: 0, ty: 0 },
  down: { at: 0, x: 0, y: 0 },
  tap: { at: 0, x: 0, y: 0 },
};

/** 쓰는 중이거나 손바닥이 닿은 손짓인지 본다. 생산 펜이 손짓의 처음과 끝을 세므로 손짓마다 꼭 물어본다. */
export function isWriting(event?: Event): boolean {
  const { FomsPen: pen, FomsPenTouch: touch } = window as WithWriting;
  const isRefused = touch?.refuse(event) ?? false;
  return isRefused || Boolean(pen?.inking?.());
}

/** 손짓을 받을 펜 화면. 닫혔거나 그림을 받지 못했으면 null 이다. */
export function usable(event?: Event): Target | null {
  if (isWriting(event) || !s.at || s.at.host.hidden || s.at.img.hidden) return null;
  return s.at.img.getAttribute('src') && !s.at.stage.classList.contains('is-broken') ? s.at : null;
}

export function apply(isSmooth = false): void {
  if (!s.at) return;
  const { viewer, stage, img } = s.at;
  stage.classList.toggle('is-anim', isSmooth);
  stage.classList.toggle('is-zoomed', s.scale > 1);
  const zoom = pageZoom();
  img.style.transform = s.scale > 1 ? `translate(${s.tx / zoom}px, ${s.ty / zoom}px) scale(${s.scale})` : '';
  const ink = stage.querySelector<SVGElement>('[data-pp-ink]');
  if (ink) ink.style.transform = img.style.transform;
  const fit = viewer.querySelector('[data-pp-pen="fit"]');
  const label = `${Math.round(s.scale * 100)}%`;
  if (fit && fit.textContent !== label) fit.textContent = label;
}

/** 1배일 때 그림 크기를 잰다. 움직이는 중이면 끝 모습에서 멈춘 뒤에 재고, 잰 크기에는 배율이 곱해져 있어 나눈다. */
export function measure({ stage, img }: Target): { w: number; h: number } {
  stage.classList.remove('is-anim');
  const { width, height } = img.getBoundingClientRect();
  s.base = { w: width / s.scale, h: height / s.scale };
  return s.base;
}

export function toOne(): void {
  s.scale = 1;
  s.tx = 0;
  s.ty = 0;
}

/** 그림 가장자리가 칸 안으로 들어오지 않게 자리를 맞춘다. */
export function clamp(at: Target): void {
  if (s.scale <= 1) {
    toOne();
    return;
  }
  const base = s.base ?? measure(at);
  const { width, height } = at.stage.getBoundingClientRect();
  const mostX = Math.max(0, (base.w * s.scale - width) / 2);
  const mostY = Math.max(0, (base.h * s.scale - height) / 2);
  s.tx = Math.max(-mostX, Math.min(mostX, s.tx));
  s.ty = Math.max(-mostY, Math.min(mostY, s.ty));
}

/** 칸 가운데에서 얼마나 떨어졌는지. 그림은 칸 가운데를 기준으로 커진다. */
export function fromCenter(stage: Element, x: number, y: number): { x: number; y: number } {
  const { left, top, width, height } = stage.getBoundingClientRect();
  return { x: x - (left + width / 2), y: y - (top + height / 2) };
}

export const within = (scale: number): number => Math.max(1, Math.min(MAX, scale));

/** 누른 자리 아래의 점이 그대로 머물게 배율을 바꾼다. */
export function zoomTo(at: Target, wanted: number, { clientX, clientY }: Point, isSmooth: boolean): void {
  const next = within(wanted);
  if (!s.base) measure(at);
  const center = fromCenter(at.stage, clientX, clientY);
  const ratio = next / s.scale;
  s.tx = center.x - ratio * (center.x - s.tx);
  s.ty = center.y - ratio * (center.y - s.ty);
  s.scale = next <= 1.01 ? 1 : next;
  clamp(at);
  apply(isSmooth);
}

export function reset(): void {
  toOne();
  s.base = null;
  s.mode = '';
  s.tap.at = 0;
  s.down.at = 0;
  apply();
}

/** 창 크기가 바뀌거나 돋보기 칸이 여닫힌 뒤 다시 재고 자리를 맞춘다. */
export function refit(): void {
  s.base = null;
  const at = s.scale > 1 ? usable() : null;
  if (!at) return;
  measure(at);
  clamp(at);
  apply();
}
