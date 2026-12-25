/** 승인 대기 화면이 함께 쓰는 문맥 · 서버 답 · 부품끼리 주고받는 모양. */

import type { ActionSpec, Card, Change, Display, FieldValue } from '../lib/types';

/** 뿌리 [data-ds-inbox] 의 data-* 에 실린 주소. */
export interface InboxUrls {
  inbox: string;
  proposals: string;
  bulk: string;
  recheck: string;
  recheckConfirm: string;
  releases: string;
  learned: string;
  page: string;
  itemBase: string;
}

/** 화면 값 — kit 의 ctx() 가 한 번만 읽는다. */
export interface InboxCtx {
  root: Element;
  /** 'inbox' · 'recheck' · 'releases' · 'requests' · 'learned'. */
  view: string;
  isAdmin: boolean;
  display: Display;
  actions: ActionSpec[];
  wideBins: string[];
  urls: InboxUrls;
}

export interface Price {
  label: string;
  value: FieldValue;
  hidden: boolean;
  exists: boolean;
}

/** 카드가 가리키는 지금 지식 글. */
export interface About {
  key: string;
  title: string;
  text: string;
  version: number | null;
  /** 카드가 생긴 뒤 지식이 바뀌었다. */
  changed_since: boolean;
}

/** 합치기 카드의 줄 재료. 지식이 없어졌으면 줄이 모두 비고 `keep_text` 가 없다. */
export interface Merge {
  keep_text?: string;
  retire?: { title: string; text: string }[];
  moves?: string[];
  drops?: string[];
  stays?: string[];
  overflow?: number;
}

/** 묶음 · 결정 기록 카드의 줄 재료. */
export interface Bundle {
  said?: string;
  links?: string[];
  held?: string[];
}

export interface Proof {
  from: 'case' | 'item' | 'none';
  text: string;
}

export interface Glance {
  from: string;
  to: string;
}

/** 연결 대상을 고를 곳 하나. */
export interface PickChoice {
  key: string;
  label: string;
  type?: string;
}

/** 승인 대기의 제안 — 바탕 `Change` 에 화면 재료가 더 붙는다. */
export interface InboxChange extends Change {
  rollback_of?: number | null;
  prices?: Price[];
  about?: About[];
  merge?: Merge;
  bundle?: Bundle;
  glance?: Glance;
  proof?: Proof;
  no_name?: boolean;
  choices?: PickChoice[];
  recheck?: { approved_on: string };
}

export interface AskAnswer {
  act: string;
  pick: string | null;
  label?: string;
  reasons?: string[];
}

/** 카드 한 장을 물음 하나로 보여 줄 때의 재료. */
export interface Ask {
  question: string | null;
  yes: AskAnswer | null;
  no: AskAnswer | null;
  unsure: boolean;
  chain: { key: string; label: string; question: string }[];
  edit: { where: 'text' | 'item'; href: string | null } | null;
}

/** 같은 종류의 제안을 한 번에 확인하는 묶음. */
export interface Group {
  id: string;
  kind: string;
  by?: string;
  key?: string;
  label?: string;
  question: string;
  count: number;
  ids: number[];
  rows: { n: number; id: number; name: string; front?: string; front_from?: string; front_to?: string }[];
}

export interface InboxCard extends Card {
  main: InboxChange;
  attached?: InboxChange[];
  ask?: Ask;
  /** 화면에서만 만드는 묶음 자리표 카드에 있다. */
  group?: Group;
}

/** GET 승인 대기 목록의 답. */
export interface InboxData {
  cards: InboxCard[];
  groups?: Group[];
  counts?: { open: number; cards: number; ai_waiting: number };
  ai?: { cap: number; used: number; left: number; per_layer?: unknown; layers?: unknown };
  /** 묶음 키 → 한 장 어림 초. */
  est_secs?: Record<string, number>;
  no_knowledge?: unknown;
}

/** 화면 본체(inbox.ts)가 다른 부품에 내놓는 것. */
export interface InboxApi {
  setCount(kind: 'knowledge' | 'actions' | 'snoozed', n: number): void;
  openAside(node: Node): void;
  closeAside(): void;
  isPhone(): boolean;
  reload(): Promise<unknown>;
  defer(cardId: number): void;
}

/** 승인 · 거절 부품이 본체에서 받는 것. */
export interface InboxHooks {
  urls: InboxUrls;
  root: Element;
  findView(changeId: number): InboxChange | null;
  reload(): Promise<unknown>;
  defer(cardId: number): void;
  status(text: string, kind?: string): void;
}
