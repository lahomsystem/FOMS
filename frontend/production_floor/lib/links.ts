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
  /** 볼 칸을 정하지 않으면 지금 칸을 다시 그린다. */
  applyView: (pane: Element | null, view?: string | null) => void;
  paneOf: (node: Element | null) => HTMLElement | null;
  cardsOf: (pane: Element) => Card[];
  closeViewer: () => void;
  srcOf: (card: Card) => string;
  go: (index: number) => void;
  at: () => { list: Card[]; index: number };
  onEscape: () => void;
  onCardUpdated: () => void;
  /** 크게 보기에 열린 카드. 닫혀 있으면 null 이다. */
  current: () => Card | null;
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
  list: (pane: Element | null) => Card[];
  sheets: (list: Card[], index: number) => { card: Card; i: number }[];
  leaveTo: (card: Card, pane: Element | null) => boolean;
  moved: (was: Card | undefined, card: Card | undefined) => void;
  /** 큰 그림이 뜰 때까지 그 장의 작은 그림을 보여 준다. */
  soon: (card: Card) => void;
  step: (direction: number) => void;
  onKey: (event: KeyboardEvent) => void;
}
export const swipe = (): Swipe | null => ask<Swipe>('FomsPartsSwipe');

/** 서버가 보내는 같이 작업하는 사람들. */
export interface CrewView {
  n?: number;
  d?: number;
  me?: string;
  who?: string;
  /** 작업 중인 칸에 적을 글. */
  head?: string;
  who_subj?: string;
  done?: string;
  basic?: string;
  once?: boolean;
  /** 나 말고 아직 끝내지 않은 사람들의 이름. */
  others_left?: string;
  others_left_subj?: string;
  tag?: string;
  /** 첫 사람이 시작한 때. */
  at?: string | null;
  day?: string | null;
  people?: { uid: number | string; name: string; done?: boolean; subj?: string; at?: string; day?: string | null; [name: string]: unknown }[];
  [name: string]: unknown;
}

/** 서버가 보내는 부품 표시 하나. */
export interface Mark {
  crew?: CrewView;
  picked_by_user_id?: number | string | null;
  picked_day?: string | null;
  picked_at?: string | null;
  handed_from_name?: string | null;
  handed_at?: string | null;
  order_id?: number;
  drawing_key?: string;
  part?: string;
  state?: string;
  /** 이번에 바뀌었는지. */
  changed?: boolean;
  picked_by_name?: string | null;
  done_by_name?: string | null;
  done_by_user_id?: number | null;
  basic_by_user_id?: number | null;
  [name: string]: unknown;
}

/** 확인 창이 열려 있는 동안 들고 있는 할 일. */
export interface Pending {
  action: string;
  cards: Card[];
  /** 누른 단추의 글. */
  run?: string;
  busy?: boolean;
  /** 사람을 골라야 하거나 창이 막 바뀌어 아직 누를 수 없다. */
  locked?: boolean;
  /** 자리를 내주거나 되돌려지는 사람. */
  target?: number | string | null;
  /** 넘겨받는 사람. */
  to?: number | null;
  /** 이어서 열 창. */
  next?: string | null;
  factory?: string | null;
  /** [제작 완료도 같이]가 보였는지와 골랐는지. */
  offered?: boolean;
  finish?: boolean;
  [name: string]: unknown;
}

/** 이제 제작 완료할 수 있는 공장. */
export interface ReadyFactory {
  factory: string;
  label: string;
  message: string;
}

/** 확인 창 안의 고르는 단추. `next` 면 바로 저장하지 않고 다음 창을 연다. */
export type Choice = readonly [action: string, text: string, tone: string, uid?: number | string | null, next?: boolean];

/** 담당을 바꿀 자리. 고르면 창에 `line` 이 보인다. */
export interface Seat {
  uid: number | string;
  text: string;
  line: string;
}

/** 확인 창에 적을 글. */
export interface ModalPlan {
  choices?: readonly Choice[];
  who?: readonly Seat[];
  /** 비우면 [닫기]다. */
  closeText?: string;
  title: string;
  body?: string;
  next?: string | null;
  locked?: boolean;
  /** 사람을 고르지 않아도 바로 시작할 수 있는 창. */
  direct?: unknown;
  line?: string;
  note?: string;
  run?: string;
  tone?: string;
  target?: number | string | null;
  [name: string]: unknown;
}

/** 카드를 고쳐 그리는 자리. */
export interface Cards {
  apply: (card: Card | null | undefined, mark: Mark | null | undefined) => void;
  /** `key` 를 비우면 그 주문의 카드를 모두 찾는다. */
  find: (orderId: number | string | undefined, key?: string | null) => Card[];
  held: (card: Card) => boolean;
  render: (card: Card) => void;
  block: (card: Card, block: { kind?: string; text?: string; why?: string; code?: string } | null | undefined) => void;
  onEscape?: () => void;
}
export const cards = (): Cards | null => ask<Cards>('FomsPartsCards');

/** 카드 단추 칸을 그릴 때 정해 주는 것. */
export interface CellOptions {
  writable: boolean;
  /** 제 파트만 보는 직원의 화면. */
  mine: boolean;
  /** [기본]이 있는 파트. */
  cut?: boolean;
  /** 파트 이름. */
  label: string;
  [name: string]: unknown;
}

/** 카드의 담당 칸과 말풍선. */
export interface Claim {
  special: (card: Card, box: Element, options: CellOptions) => boolean;
  held: (card: Card, head: string, cls: string, small?: string | null) => HTMLElement;
  renderTag: (card: Card, writable: boolean) => void;
  setMarkAttrs: (card: Card, mark: Mark) => void;
  busy: (card: Card) => boolean;
  recheck: (card: Card) => void;
  heldNote: (card: Card) => string;
  sinceAt: (iso: string) => string;
  sinceText: (pickedDay: string) => string;
  josa: (name: string, open: string, closed: string) => string;
  notice: (card: Card, text: string) => void;
}
export const claim = (): Claim | null => ask<Claim>('FomsPartsClaim');

/** 한 도면을 같이 작업하는 사람들. */
export interface Crew {
  of: (card: Card | null) => CrewView;
  setAttrs: (card: Card, mark: Mark) => CrewView;
  render: (card: Card, box: Element, options: CellOptions) => boolean;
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

/** 이제 제작 완료할 수 있는 주문. 공장이나 날짜로 나눈 주문은 그 몫만이다. */
export interface FinishOffer extends Partial<Omit<ReadyFactory, 'factory'>> {
  factory?: string | null;
  date?: string | null;
  sheets?: number;
  /** 단추에 적을 글. */
  run?: string;
}

/** 검수 마지막 장의 제작 완료. */
export interface Finish {
  offer: (pending: Pending, action: string, card: Card) => void;
  row: (card: Card, box: Element, canUndo: boolean, word: string, label: string) => boolean;
  set: (id: number | string, value: FinishOffer | null) => void;
}
export const finish = (): Finish | null => ask<Finish>('FomsPartsFinish');

/** 카드 칸을 가까운 자리에 놓는다. */
export type Near = (box: Element) => void;
export const near = (): Near | null => ask<Near>('FomsPartsNear');

/** 저장한 뒤 화면을 이어 고치는 부품이 걸어 두는 함수. */
export interface Hooks {
  /** 저장한 카드를 다른 탭으로 옮기고 알림 뒤에 붙일 글을 돌려준다. */
  flowWrote?: (action: string, cards: Card[], data: unknown) => string;
  /** 받아 온 표시로 카드를 고쳤다. `flowOrphan` 은 그 도면의 카드가 화면에 없을 때다. */
  flowSynced?: (card: Card, mark: Mark) => void;
  flowOrphan?: (mark: Mark) => void;
  /** 도면이 바뀌어 지금 보는 화면을 다시 받는다. */
  flowReload?: () => boolean;
  /** 카드가 판에서 빠져 같은 색 장 수를 다시 센다. */
  freshApi?: { recolor: () => void };
  /** 표시를 지금 다시 받는다. `true` 면 확인 창에 걸린 카드도 막힌 것으로 고친다. 지금 받을 수 없으면 false 다. */
  syncTick?: (now?: boolean) => boolean;
  /** 받아 온 주문별 도면 목록(`dkeys`)을 화면의 카드와 견준다. */
  liveSeen?: (blocks: Record<string, { dkeys?: unknown; hold?: unknown } | null>) => void;
}
export const hooks = (): Hooks | null => ask<Hooks>('__FOMS_PROD_PARTS_BOUND');

/** 도면 카드의 확인 창. */
export interface Modal {
  plan: (action: string, card: Card) => ModalPlan;
  bulkPlan: (list: Card[]) => ModalPlan;
  ownerNote: (card: Card) => string;
  firstLine: (action: string, list: Card[]) => string;
  listItem: (card: Card, line: string | undefined, tone?: string) => HTMLLIElement;
  open: (plan: ModalPlan, items: Node[], opener: Element | null, card: Card | null) => void;
  close: () => void;
  busy: (on: boolean, runText?: string) => void;
  /** 취소 창이 덧붙이는 셋. 취소하면 제작 시작도 취소되는지 물어 두고, 본 대로만 되게 한다. */
  cancelLine?: (pending: Pending, plan: ModalPlan, bodyFor: (action: string, target?: number | null) => Record<string, unknown>) => void;
  seenCancel?: (pending: Pending, body: Record<string, unknown>) => void;
  staleCancel?: (pending: Pending, code: string | undefined, text: string) => boolean;
  error: (text: string) => void;
  lost: (text: string, nowLine: string) => void;
  nowLine: (mark: Mark | undefined) => string;
  complete: (card: Card, sheets: number | string | Omit<ReadyFactory, 'factory'>, pending: Pending) => void;
  pick: (button: Element) => void;
  heldSince: (card: Card | null, subject?: string, iso?: string) => string;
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
