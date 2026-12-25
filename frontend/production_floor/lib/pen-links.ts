/** 도면 구역이 내놓는 펜 스크립트를 찾는다. */
import { ask } from '../../shell/hub';

type Card = HTMLElement;

/** 크게 보기에 띄울 그림. 'orig' 는 원본이고, 나머지는 생산 기록이다. */
export type Shown = string;

/** 도면에 펜으로 쓰는 화면. 처음 쓸 때 받는다. */
export interface Pen {
  start: (page: { viewer: HTMLElement; img: HTMLImageElement; card: Card; done: (show: Shown | null) => void }) => unknown;
  cancel: () => void;
  editing: (viewer?: Element | null) => boolean;
  inking: () => boolean;
}
export const pen = (): Pen | null => ask<Pen>('FomsPen');

/** 펜을 쓰는 동안 화면에 닿은 손날을 가려낸다. 펜 화면과 함께 받는다. */
export interface PenTouch {
  refuse: (event?: Event) => boolean;
}
export const penTouch = (): PenTouch | null => ask<PenTouch>('FomsPenTouch');

/** 사람마다 따로 남긴 생산 기록. */
export interface PenOwners {
  first: (card: Card | undefined, settings: Record<string, unknown>) => Shown;
  src: (card: Card, show: Shown) => string;
  render: (bar: Element, card: Card, show: Shown, isImage: boolean) => void;
  done: (card: Card, show: Shown | null, before: Shown) => Shown;
}
export const penOwners = (): PenOwners | null => ask<PenOwners>('FomsPenOwners');
