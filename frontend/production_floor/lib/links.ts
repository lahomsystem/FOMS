/**
 * 따로 묶인 스크립트와 서로를 부르는 부품이 상대를 찾는 자리.
 *
 * 묶음은 화면마다 다르게 실려 상대가 없을 수 있다. 그래서 부를 때마다 찾고, 없으면 null 이다.
 * 이름은 옛 전역 이름 그대로다. 펜 · 도면 요청처럼 아직 옛 코드인 스크립트도 같은 이름으로 찾는다.
 */

import { ask } from '../../shell/hub';
import type { BoardConfig } from './home';

type Card = HTMLElement;
type Values = Record<string, string | number | null | undefined>;

/** 화면 글 표. */
export interface Words {
  t?: (text: string, values?: Values) => string;
  text?: (text: string) => string;
  on?: () => boolean;
  raw?: <E extends Element>(node: E) => E;
  name?: (text: string) => string;
  tree?: (node: Node) => void;
}
export const words = (): Words | null => ask<Words>('FomsProdLang');

/** 도면 판과 크게 보기. */
export interface Board {
  cfg: BoardConfig;
  root: HTMLElement;
  applyView: (pane: Element, view: string) => void;
  paneOf: (node: Element | null) => HTMLElement | null;
  cardsOf: (pane: Element) => Card[];
  closeViewer: () => void;
  srcOf: (card: Card) => string;
  go: (index: number) => void;
  at: () => { list: Card[]; index: number; [name: string]: unknown };
}
export const board = (): Board | null => ask<Board>('FomsPartsBoard');

/** 크게 보기의 확대. */
export interface Zoom {
  reset: () => void;
  refit: () => void;
  onMouseMove: (event: MouseEvent) => void;
  onMouseUp: () => void;
  state: () => { scale: number; tx: number; ty: number };
}
export const zoom = (): Zoom | null => ask<Zoom>('FomsPartsZoom');

/** 크게 보기의 옆으로 넘기기. */
export interface Swipe {
  list: (pane: Element) => Card[];
  sheets: (list: Card[], index: number) => Card[];
  leaveTo: (card: Card, pane: Element) => Card | null;
  moved: (was: number, card: Card) => void;
  step: (direction: number) => void;
  onKey: (event: KeyboardEvent) => boolean;
}
export const swipe = (): Swipe | null => ask<Swipe>('FomsPartsSwipe');

/** 서버가 보내는 같이 작업하는 사람들. */
export interface CrewView {
  n?: number;
  d?: number;
  me?: string;
  who?: string;
  who_subj?: string;
  done?: string;
  basic?: string;
  once?: boolean;
  others_left?: boolean;
  people?: { uid: number | string; name: string; done?: boolean; [name: string]: unknown }[];
  [name: string]: unknown;
}

/** 서버가 보내는 부품 표시 하나. */
export interface Mark {
  crew?: CrewView;
  [name: string]: unknown;
}

/** 확인 창이 열려 있는 동안 들고 있는 할 일. */
export interface Pending {
  action: string;
  cards: Card[];
  [name: string]: unknown;
}

/** 확인 창에 적을 글. */
export interface ModalPlan {
  title: string;
  line?: string;
  note?: string;
  run?: string;
  tone?: string;
  target?: number;
  [name: string]: unknown;
}

/** 카드를 고쳐 그리는 자리. */
export interface Cards {
  apply: (card: Card, mark: Mark) => void;
  find: (orderId: number | string, key: string) => Card | null;
  held: (card: Card) => boolean;
  render: (card: Card) => void;
  block: (card: Card, block: unknown) => void;
  onEscape?: () => boolean;
}
export const cards = (): Cards | null => ask<Cards>('FomsPartsCards');

/** 남이 맡은 카드. */
export interface Claim {
  special: (card: Card, box: Element, count: unknown) => boolean;
  held: (card: Card, head: string, cls: string, small: string) => HTMLElement;
  renderTag: (card: Card, writable: boolean) => void;
  setMarkAttrs: (card: Card, mark: Mark) => void;
  busy: (card: Card) => boolean;
  recheck: (card: Card) => void;
  heldNote: (card: Card) => string;
  sinceAt: (iso: string) => string;
  sinceText: (pickedDay: string) => string;
  hideWhy: () => void;
  josa: (name: string, open: string, closed: string) => string;
  say: (card: Card, text: string) => void;
  notice: (card: Card, text: string) => void;
}
export const claim = (): Claim | null => ask<Claim>('FomsPartsClaim');

/** 한 도면을 같이 작업하는 사람들. */
export interface Crew {
  of: (card: Card | null) => CrewView;
  setAttrs: (card: Card, mark: Mark) => CrewView;
  render: (card: Card, box: Element, options: unknown) => boolean;
  plan: (action: string, card: Card) => ModalPlan | null;
  notice: (card: Card, text: string) => void;
}
export const crew = (): Crew | null => ask<Crew>('FomsPartsCrew');

/** 다른 사람에게 넘기기. */
export interface Give {
  plan: (card: Card, seat: unknown) => ModalPlan | null;
  load: (pending: Pending, card: Card, start: boolean) => void;
}
export const give = (): Give | null => ask<Give>('FomsPartsGive');

/** 검수 마지막 장의 제작 완료. */
export interface Finish {
  offer: (pending: Pending, action: string, card: Card) => void;
  last: (action: string, card: Card | null) => boolean;
  row: (...values: unknown[]) => unknown;
  set: (id: number | string, value: unknown) => void;
}
export const finish = (): Finish | null => ask<Finish>('FomsPartsFinish');

/** 카드 칸을 가까운 자리에 놓는다. */
export type Near = (box: Element) => void;
export const near = (): Near | null => ask<Near>('FomsPartsNear');

/** 도면 카드의 확인 창. */
export interface Modal {
  plan: (action: string, card: Card) => ModalPlan;
  bulkPlan: (list: Card[]) => ModalPlan;
  ownerNote: (card: Card) => string;
  firstLine: (action: string, list: Card[]) => string;
  listItem: (card: Card, line: string, tone?: string) => HTMLLIElement;
  open: (plan: ModalPlan, items: Node[], opener: Element | null, card: Card | null) => void;
  close: () => void;
  busy: (on: boolean, runText?: string) => void;
  error: (text: string) => void;
  lost: (text: string, nowLine: string) => void;
  nowLine: (mark: Mark) => string;
  complete: (card: Card, sheets: number, pending: Pending) => void;
  pick: (button: Element) => void;
  heldSince: (card: Card, subject: string, iso: string) => string;
  heldTitle: (card: Card, names: string) => string;
  toward: (name: string) => string;
  turn: () => number;
  runBtn: () => HTMLButtonElement;
  setText: (selector: string, text: string) => void;
}
export const modal = (): Modal | null => ask<Modal>('FomsPartsModal');

/** 검수 사진 칸. */
export interface InspectPhotos {
  offer: (pending: Pending, action: string, card: Card) => void;
  paint: () => void;
}
export const inspectPhotos = (): InspectPhotos | null => ask<InspectPhotos>('FomsInspectPhotos');

/** 첫 화면에 끼워 여는 작업 시트. */
export interface SheetPage {
  init: () => void;
}
export const sheetPage = (): SheetPage | null => ask<SheetPage>('FomsProductionSheetPage');

/** 공정을 체크하기 전에 묻는 창과 안내 글. */
export interface SheetParts {
  beforeToggle: (page: HTMLElement, button: HTMLElement, done: boolean, go: (...values: unknown[]) => void, no?: () => void) => boolean;
  refused: (page: HTMLElement, result: unknown) => boolean;
  render: (page: HTMLElement, payload: unknown) => void;
  why: (page: HTMLElement) => string;
  showWhy: (status: Element, text: string) => void;
  renderLog: (list: Element, items: unknown[], keys?: unknown, gone?: unknown) => void;
  confirm: (options: Record<string, unknown>) => void;
}
export const sheetParts = (): SheetParts | null => ask<SheetParts>('FomsSheetParts');
