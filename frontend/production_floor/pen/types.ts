/** 도면에 펜으로 쓴 것과, 그것을 그리는 판의 꼴. 서버와 주고받는 기록은 `InkObject` 의 목록이다. */

/** 기록 좌표. 그림의 가로를 1478 로 본다. */
export type Point = [x: number, y: number];

export interface Line {
  type: 'pen' | 'arrow';
  /** x, y 를 번갈아 이어 적은 것. */
  points: number[];
  stroke: string;
  strokeWidth: number;
  opacity?: number;
}

export interface Label {
  type: 'text';
  x: number;
  y: number;
  text: string;
  fill: string;
  fontSize: number;
}

export interface Box {
  type: 'rect';
  x: number;
  y: number;
  w: number;
  h: number;
  fill: string;
}

export type InkObject = Line | Label | Box;

export type Tool = 'pen' | 'marker' | 'text' | 'arrow' | 'erase' | 'white';

/** 되돌리기에 쓰는 사본. `rev` 는 그때의 바뀜 번호다. */
export interface Snapshot {
  objs: InkObject[];
  rev: number;
}

/** 지금 화면에 대고 있는 펜 하나. */
export interface Touching {
  id: number;
  tool: Tool;
  pushed: boolean;
  at: Point;
  x: number;
  y: number;
  obj?: Line | Box;
}

export interface Size {
  w: number;
  h: number;
}

/** 판 하나의 지금 상태. 판을 이루는 파일들이 함께 읽고 고친다. */
export interface Board {
  objs: InkObject[];
  rev: number;
  saved: number;
  seq: number;
  /** 화면 1px 이 기록 좌표로 얼마인지. */
  px: number;
  hist: Snapshot[];
  redo: Snapshot[];
  tool: Tool;
  color: string;
  width: number;
  /** 형광펜과 화이트는 색과 굵기를 따로 갖는다. */
  mcolor: string;
  mwidth: number;
  wwidth: number;
  wmode: 'brush' | 'rect';
  eraser: string;
  enabled: boolean;
  dead: boolean;
  active: Touching | null;
  svg: SVGSVGElement | null;
  /** 마지막에 그린 것. */
  lastG: SVGGElement | null;
  base: Size;
  natural: Size;
  textAt: Point | null;
}

/** 판의 안쪽. 돋보기와 태블릿 앱이 같은 판에 이어 쓸 때만 쓴다. */
export interface BoardInside {
  s: Board;
  stage: HTMLElement;
  push: () => void;
  full: () => boolean;
  startObj: (at: Point) => Line | Box;
  addPoint: (touching: Touching, at: Point) => boolean;
  draw: (object: InkObject, index: number) => SVGGElement;
  paint: () => void;
  changed: () => void;
}

/** 판에서 고르거나 읽는 값. */
export interface Choices {
  tool: Tool;
  color: string;
  width: number;
  eraser: string;
  wmode: 'brush' | 'rect';
}

/** 도면 위에 쓰는 판 하나. */
export interface Ink {
  mount: (objects: unknown, note?: { base_w?: unknown; base_h?: unknown } | null) => Promise<boolean>;
  fit: () => void;
  toPng: () => Promise<Blob | null>;
  undo: () => void;
  redo: () => void;
  destroy: () => void;
  commitText: () => void;
  dropText: () => void;
  enable: (yes: boolean) => void;
  set: (name: keyof Choices, value: string | number) => void;
  get: <K extends keyof Choices>(name: K) => Choices[K];
  canUndo: () => boolean;
  canRedo: () => boolean;
  dirty: () => boolean;
  objects: () => InkObject[];
  base: () => Size;
  inking: () => boolean;
  native: () => BoardInside;
}

/** 판을 만들 때 받는 것. */
export interface InkOptions {
  stage: HTMLElement;
  img: HTMLImageElement;
  text?: HTMLInputElement | null;
  onChange?: () => void;
  onLimit?: () => void;
}
