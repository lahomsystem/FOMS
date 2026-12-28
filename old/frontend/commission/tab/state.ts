/** 영업 수수료 탭 하나의 상태: 뿌리, 요소, 주소, 화면이 가진 값. */

import { find, need } from '../lib/dom';
import { emptyParts, type Parts } from './parts';

export type Basis = 'completion' | 'measurement';

export interface SelfEdit {
  field: string;
  at?: string;
}

/** 서버가 주는 줄 하나. */
export interface Row {
  order_id: number | string;
  customer_name?: string;
  product_summary?: string;
  construction_date?: string | null;
  measurement_date?: string | null;
  deal_type?: string;
  state?: string;
  shipping_price?: number | null;
  install_cost?: number | null;
  deduction_total?: number | null;
  rate_bp?: number | null;
  rate_override_bp?: number | null;
  commission?: number | null;
  input_version?: number | string | null;
  self_edits?: SelfEdit[];
  drawings?: Drawing[];
  deductions?: Deduction[];
}

/** 줄에 붙은 확정 도면 하나. */
export interface Drawing {
  view_url?: string;
  download_url?: string;
  filename?: string;
  key?: string;
  is_image?: boolean;
}

export interface Deduction {
  id?: number | string;
  amount?: number | null;
  reason?: string;
}

/** 마감 때 굳힌 줄 하나. */
export interface ClosingLine {
  kind?: string;
  completion_month?: string;
  order_id?: number | string;
  label?: string;
  deal_type?: string;
  shipping_price?: number | null;
  install_cost?: number | null;
  deduction_total?: number | null;
  rate_bp?: number | null;
  commission?: number | null;
}

/** 마감 합계와 세금. 미리 보기와 마감 기록이 같은 이름을 쓴다. */
export interface Totals {
  gross?: number | null;
  tax_income?: number | null;
  tax_local?: number | null;
  vat?: number | null;
  net?: number | null;
}

export interface Closing extends Totals {
  id: number | string;
  user_id?: number | string;
  month?: string;
  line_count?: number;
  status?: string;
  paid_at?: string | null;
  closed_at?: string | null;
  tax_type?: string;
  lines?: (ClosingLine | null)[];
}

export interface Freelancer {
  user_id: number | string;
  match_name: string;
}

export interface NearMiss {
  order_id: number | string;
  customer_name?: string;
  name_seen?: string;
}

export type EditField = 'install_cost' | 'rate_override_bp';

/** 한 주문의 저장 줄. 요청은 하나씩만 보내고, 그동안 들어온 값은 `next` 에 모은다. */
export interface SaveSlot {
  pending: boolean;
  next: Partial<Record<EditField, number | null>> | null;
  sent: Partial<Record<EditField, number | null>>;
}

export interface TabState {
  freelancers: Freelancer[];
  userId: string | null;
  month: string;
  basis: Basis;
  rows: Row[];
  /** 표를 다시 읽을 때마다 올린다. 늦게 온 옛 답은 버린다. */
  seq: number;
  loaded: boolean;
  dedOrderId: string | null;
  dedBusy: boolean;
  closings: Closing[];
  closingSeq: number;
  peekId: string | null;
  peekSheet: number;
}

export interface TabUrls {
  freelancers: string;
  rows: string;
  input: string;
  order: string;
  closings: string;
  exportCsv: string;
}

export type Els = ReturnType<typeof collectEls>;

export interface Tab {
  root: HTMLElement;
  els: Els;
  urls: TabUrls;
  queue: Map<string, SaveSlot>;
  state: TabState;
  parts: Parts;
}

function collectEls(root: HTMLElement) {
  const q = (name: string): HTMLElement => need(root, `[data-settlement-cm-${name}]`);
  return {
    user: need<HTMLSelectElement>(root, '[data-settlement-cm-user]'),
    month: need<HTMLInputElement>(root, '[data-settlement-cm-month]'),
    basis: Array.from(root.querySelectorAll<HTMLElement>('[data-settlement-cm-basis]')),
    forecastNote: q('forecast-note'),
    dateHead: q('date-head'),
    constructionHead: q('construction-head'),
    near: q('near'),
    nearText: q('near-text'),
    nearList: q('near-list'),
    msg: q('msg'),
    loading: q('loading'),
    empty: q('empty'),
    gridwrap: q('gridwrap'),
    total: q('total'),
    rows: q('rows'),
    dialog: find<HTMLDialogElement>(root, '[data-settlement-cm-dialog]'),
  };
}

function urlsOf(root: HTMLElement): TabUrls {
  const at = (name: string): string => root.getAttribute(`data-settlement-cm-${name}-api`) ?? '';
  return {
    freelancers: at('freelancers'), rows: at('rows'), input: at('input'),
    order: at('order'), closings: at('closings'), exportCsv: at('export'),
  };
}

function firstState(): TabState {
  return {
    freelancers: [], userId: null, month: '', basis: 'completion', rows: [], seq: 0,
    loaded: false, dedOrderId: null, dedBusy: false, closings: [], closingSeq: 0,
    peekId: null, peekSheet: 0,
  };
}

/** 사람 · 달 · 줄 칸이 없는 화면이면 null 이다. */
export function makeTab(root: HTMLElement): Tab | null {
  const needed = ['user', 'month', 'rows'];
  if (needed.some((name) => !find(root, `[data-settlement-cm-${name}]`))) return null;
  return {
    root, els: collectEls(root), urls: urlsOf(root), queue: new Map(), state: firstState(), parts: emptyParts(),
  };
}

export function rowOf(tab: Tab, orderId: number | string): Row | null {
  const id = String(orderId);
  return tab.state.rows.find((row) => String(row.order_id) === id) ?? null;
}

export function freelancerName(tab: Tab): string {
  const id = String(tab.state.userId);
  return tab.state.freelancers.find((person) => String(person.user_id) === id)?.match_name ?? '';
}

/** 위 줄의 한 줄 안내. 빈 글이면 닫는다. */
export function notice(tab: Tab, text: string, isError: boolean): void {
  const node = tab.els.msg;
  node.textContent = text || '';
  node.classList.toggle('s-cm-msg--error', isError);
  node.hidden = !text;
}
