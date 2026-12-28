/** 펜 묶음과 도면 수정 요청 묶음이 내놓은 것을 찾는다. 따로 받는 묶음이라 없을 수 있다. */
import { ask } from '../../shell/hub';
import type { Touching } from '../pen/types';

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

/** 펜 끝이 닿았는지와, 펜을 쓰는 동안 화면에 닿은 손날을 가려낸다. 펜 화면과 함께 받는다. */
export interface PenTouch {
  down: (event: PointerEvent) => 'ok' | 'no';
  move: (event: PointerEvent, active: Touching | null) => 'ok' | 'end' | 'start';
  refuse: (event?: Event) => boolean;
}
export const penTouch = (): PenTouch | null => ask<PenTouch>('FomsPenTouch');

/** 수정을 요청할 수 있는 도면 하나. `key` 는 없을 수 있다. */
export interface RequestSheet {
  no: number | string;
  key?: string;
  sheet_id?: number | string;
}

/** 열려 있는 [도면 수정 요청] 창. 창을 열 때마다 새 객체다. */
export interface RequestState {
  orderId: string | null;
  opts: RequestSheet[];
  /** 고른 도면 번호. */
  picked: Record<string, boolean>;
  /** 창을 연 단추. 크게 보기 위쪽의 [도면팀에 수정 요청]으로 열었으면 내 펜 기록도 함께 보낸다. */
  opener: HTMLElement;
}

/** 도면 수정 요청. 창이 닫혀 있으면 `state` 가 null 을 준다. */
export interface PartRequest {
  /** `mark` 는 요청할 수 있는 도면을 적어 둔 카드의 표시다. */
  open: (mark: Element, opener: HTMLElement) => void;
  state: () => RequestState | null;
}
export const partRequest = (): PartRequest | null => ask<PartRequest>('FomsPartRequest');

/** 사람마다 따로 남긴 생산 기록. */
export interface PenOwners {
  first: (card: Card | undefined, settings: Record<string, unknown>) => Shown;
  src: (card: Card, show: Shown) => string;
  render: (bar: Element, card: Card, show: Shown, isImage: boolean) => void;
  done: (card: Card, show: Shown | null, before: Shown) => Shown;
  /** 요청에 내 생산 기록을 함께 보낼 때 그 기록을 합친 그림의 주소. */
  penUrl: (request: RequestState, sheet: RequestSheet) => string;
  /** 요청 본문에 더할 내 펜 기록. 함께 보내지 않을 때는 빈 객체다. */
  penNote: (request: RequestState) => { pen_note?: { note_id: number } };
}
export const penOwners = (): PenOwners | null => ask<PenOwners>('FomsPenOwners');
