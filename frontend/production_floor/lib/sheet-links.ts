/** 작업 시트의 부품이 서로 찾는 자리. */
import { ask } from '../../shell/hub';

/** 첫 화면에 끼워 여는 작업 시트. */
export interface SheetPage {
  init: () => void;
}
export const sheetPage = (): SheetPage | null => ask<SheetPage>('FomsProductionSheetPage');

/** 단추 둘짜리 확인 창에 채울 것. */
export interface ConfirmOptions {
  title: string;
  body?: string;
  yes: string;
  /** 비우면 '취소' 다. */
  no?: string;
  /** 창을 닫으면 초점이 돌아갈 단추. */
  opener?: HTMLElement | null;
  go: () => void;
  cancel?: () => void;
}

/** 바뀐 기록 한 건. */
export interface LogItem {
  kind: string;
  at?: string | null;
  part?: string | null;
  /** 도면 없는 주문의 카드는 `@order`, 공정 칸에서 한 일은 비어 있다. */
  drawing_key?: string | null;
  by_name?: string | null;
  from_name?: string | null;
  to_name?: string | null;
  target_name?: string | null;
  holder_name?: string | null;
  via?: string | null;
  /** 서버가 정해 준 낱말. 있으면 `kind` 대신 쓴다. */
  word?: string | null;
}

/** 공정을 체크하기 전에 묻는 창과 안내 글. */
export interface SheetParts {
  beforeToggle: (page: HTMLElement, button: HTMLElement, done: boolean, go: () => void, no?: () => void) => void;
  /** 공정 칸 아래에 거절한 까닭을 보였으면 true. */
  refused: (page: HTMLElement, result: unknown) => boolean;
  render: (page: HTMLElement, payload: unknown) => void;
  /** 카드 자료로 까닭을 댈 수 없으면 null. */
  why: (page: HTMLElement) => string | null;
  showWhy: (status: Element | null, text: string) => void;
  /** `keys` 는 지금 도면, `gone` 은 품목이 취소되어 빠진 도면이다. */
  renderLog: (list: Element, items: LogItem[], keys: string[], gone?: string[]) => void;
  /** 확인 창이 없는 화면이면 false. */
  confirm: (options: ConfirmOptions) => boolean;
}
export const sheetParts = (): SheetParts | null => ask<SheetParts>('FomsSheetParts');

/** 고른 것을 저장 요청에 싣는 꼴. */
export interface ReworkPick {
  keys?: string[];
  steps?: string[];
}

/** 수정 제작이나 완료 취소를 할 도면을 고르는 창과, 저장한 뒤의 알림. */
export interface SheetRework {
  /** 고르는 창이 없는 화면이면 false. */
  ask: (button: HTMLElement | null, go: (picked: ReworkPick, note: string) => void, undo?: boolean) => boolean;
  undo: (button: HTMLElement | null, go: (picked: ReworkPick, note: string) => void) => boolean;
  note: (text?: string) => void;
  done: (orderId: string | number, text: string | undefined, path: string) => void;
}

/** 공정 줄마다 고른 주문 하나를 보여 주는 판. */
export interface StepPanes {
  select: (row: Element) => void;
  ensure: (queue: Element) => void;
  isGone: (queue: Element) => boolean;
}

/** 판을 새로 받는 부품. */
export interface StepPaneMaker {
  /** `hrefOf` 는 줄의 링크 주소를 준다. */
  create: (hrefOf: (row: Element) => string) => StepPanes;
  /** 고른 줄이 목록 밖에 있으면 보이는 자리로 굴린다. */
  reveal: (queue: Element) => void;
}
export const stepPanes = (): StepPaneMaker | null => ask<StepPaneMaker>('FomsProdStepPanes');

/** PC 도면 목록 창의 한 줄. 글은 서버가 적은 그대로 보인다. */
export interface PartRow {
  key: string;
  /** '도면 1/3' */
  label: string;
  item: string;
  filename?: string;
  view_url?: string;
  thumb?: string | null;
  state: string;
  word: string;
  note?: string | null;
  /** 시작하고 완료한 사람마다 한 조각. */
  lines?: string[];
  /** 담당이 바뀌었다는 글. */
  handed?: string | null;
  block?: { kind: string; text: string; why?: string } | null;
  /** 누를 수 있는 단추. 없으면 단추를 그리지 않는다. */
  act?: 'check' | 'uncheck' | null;
  /** 화면이 본 상태. 그사이 다른 사람이 바꿨는지 서버가 견준다. */
  seen: string;
  /** 완료를 취소할 때 시작까지 취소한다. */
  undo_releases?: boolean;
  /** 엣지 창에만 있는 색 이름. */
  color?: { segs: { text: string; rare?: boolean }[] };
  factory?: number;
  factory_label?: string;
  /** 보류한 제품의 도면이면 그 까닭. */
  hold?: string;
}

/** 주문 하나의 한 공정 도면 목록. */
export interface PartSheet {
  order_id: number;
  customer_name: string;
  part: string;
  label: string;
  total: number;
  me?: number | null;
  can_write?: boolean;
  notice?: string | null;
  start_note?: string | null;
  /** 이 주문의 보류와 까닭. */
  hold?: string;
  /** 작업 시트에서 통째로 완료한 공정이다. */
  hand_off?: boolean;
  rows: PartRow[];
  keys?: string[];
  cancel_keys?: string[];
  sheets?: unknown;
  parts?: unknown;
  fix?: unknown;
  /** 첫 화면 줄에 바꿔 끼울 칸. 생산을 벗어난 주문이면 없다. */
  cells_html?: string | null;
  status_html?: string | null;
  late?: string | null;
}

/** PC 도면 목록 창에서 저장한 결과. */
export interface PcSaved {
  ok: boolean;
  data?: { mark?: { state?: string; holders?: { user_id?: number | null; done?: unknown }[] }; order_ready?: unknown };
  message: string;
  notice?: string;
  /** 주문이 생산을 벗어나 창을 닫을 때 화면을 다시 받아야 한다. */
  reload?: boolean;
}

/** PC 도면 목록 창의 저장. [고치기]를 켠 화면에만 있다. */
export interface PcSheetWrite {
  check: (sheet: PartSheet, row: PartRow) => Promise<PcSaved>;
  uncheck: (sheet: PartSheet, row: PartRow) => Promise<PcSaved>;
  stepSet: (sheet: PartSheet, done: boolean) => Promise<PcSaved>;
  /** 제작 완료할지 묻는다. 물을 자리가 없으면 false 다. */
  ask: (box: HTMLElement, sheet: PartSheet) => boolean;
  hideAsk: (box: HTMLElement) => void;
  complete: (box: HTMLElement, sheet: PartSheet) => Promise<PcSaved>;
  afterClose: (root: HTMLElement, reload: boolean) => void;
}
export const pcSheetWrite = (): PcSheetWrite | null => ask<PcSheetWrite>('FomsPcSheetWrite');
