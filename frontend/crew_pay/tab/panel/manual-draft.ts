/** 직접 넣는 줄에 쓰던 값. 창은 다시 받을 때마다 새로 그려지므로 값은 여기에 두고, 저장했을 때만 비운다. */

import { request } from '../server';
import type { RequestFailed } from '../server';
import type { Tab } from '../state';
import type { ManualLine } from '../line-types';
import type { Person } from '../types';
import { readDecimal, readWon } from '../words';

export type Key = 'date' | 'order' | 'item' | 'units' | 'work' | 'freight';

/** 적힌 번호로 찾은 주문. */
interface Lookup {
  number: string;
  done: boolean;
  found: Pick<ManualLine, 'customer_name' | 'address'>;
  /** 못 찾은 까닭. */
  refusal: string;
  /** 연결이 끊겼던 것이라 저장할 때 다시 찾아본다. */
  retry: boolean;
  job: Promise<void>;
}

/** 입력 줄 하나. 칸의 값은 적은 글 그대로 둔다. */
export interface Draft extends Record<Key, string> {
  /** 고치는 줄의 번호. 새로 넣는 줄이면 null 이다. */
  id: number | null;
  lookup: Lookup | null;
  message: string;
  busy: boolean;
  /** 지금 화면에 있는 줄을 다시 칠한다. 이름을 주면 그 칸으로 간다. */
  repaint(focus?: Key): void;
}

/** 새로 넣는 줄과 고치는 줄. */
export interface Drafts {
  adding: Draft;
  editing: Draft | null;
}

const kept = new WeakMap<Tab, Map<string, Drafts>>();
const nothing = (): void => undefined;

export function emptyDraft(date: string): Draft {
  return {
    id: null, date, order: '', item: '', units: '', work: '', freight: '', lookup: null, message: '', busy: false, repaint: nothing,
  };
}

export function draftOf(date: string, line: ManualLine): Draft {
  const order = String(line.order_id);
  return {
    ...emptyDraft(date), id: line.id ?? null, order, item: line.item_name ?? '',
    units: String(line.units), work: String(line.work), freight: String(line.freight),
    lookup: { number: order, done: true, found: line, refusal: '', retry: false, job: Promise.resolve() },
  };
}

/** 이 기사님의 이 달(날짜로 보면 그날) 입력 줄. */
export function draftsOf(tab: Tab, person: Person): Drafts {
  const { mode, month, day } = tab.state;
  const shownDay = mode === 'day' ? day : '';
  const all = kept.get(tab) ?? new Map<string, Drafts>();
  kept.set(tab, all);
  const key = [person.worker_key, month, shownDay].join('|');
  const drafts = all.get(key) ?? { adding: emptyDraft(shownDay), editing: null };
  all.set(key, drafts);
  return drafts;
}

export function manualUrl(tab: Tab): string {
  return tab.root.getAttribute('data-settlement-ip-manual-api') || '/api/installer-pay/manual-lines';
}

/** 적은 글에서 주문 번호만 읽는다. 앞의 # 과 0 은 떼고, 숫자가 아니면 빈 글이다. */
export function orderNumber(text: string): string {
  const digits = text.replace(/[\s#]/g, '');
  return /^\d+$/.test(digits) ? String(parseInt(digits, 10)) : '';
}

async function lookUp(tab: Tab, draft: Draft, lookup: Lookup): Promise<void> {
  try {
    const url = `${manualUrl(tab)}/order/${encodeURIComponent(lookup.number)}`;
    lookup.found = (await request<Lookup['found']>('GET', url)).data || {};
  } catch (error) {
    const { message, status } = error as RequestFailed;
    lookup.refusal = message;
    lookup.retry = status !== 404;
  }
  lookup.done = true;
  if (draft.lookup === lookup) draft.repaint();
}

/** 번호 하나에 한 번만 묻는다. 그사이 번호를 바꾸면 늦게 온 답은 화면에 보이지 않는다. */
export function findOrder(tab: Tab, draft: Draft): Promise<void> {
  const number = orderNumber(draft.order);
  if (draft.lookup?.number === number && !draft.lookup.retry) return draft.lookup.job;
  const lookup: Lookup = { number, done: false, found: {}, refusal: '', retry: false, job: Promise.resolve() };
  draft.lookup = lookup;
  lookup.job = lookUp(tab, draft, lookup);
  draft.repaint();
  return lookup.job;
}

/** 빠졌거나 틀린 첫 칸과 안내 글. 빈 시공비는 막지만 0 은 받는다. */
export function firstWrong(draft: Draft): { key: Key; text: string } | null {
  const work = readWon(draft.work);
  const checks: readonly (readonly [boolean, Key, string])[] = [
    [!draft.date, 'date', '날짜를 골라 주세요.'],
    [!draft.order.trim(), 'order', '주문 번호를 적어 주세요.'],
    [!orderNumber(draft.order), 'order', '주문 번호는 숫자로 적어 주세요.'],
    [!draft.item.trim(), 'item', '제품을 적어 주세요.'],
    [Number.isNaN(readDecimal(draft.units)), 'units', '자수는 2.5처럼 숫자로 적어 주세요.'],
    [work === null, 'work', '시공비를 적어 주세요. 드릴 돈이 없으면 0을 적어 주세요.'],
    [Number.isNaN(work), 'work', '시공비는 원 단위 숫자로 적어 주세요.'],
    [Number.isNaN(readWon(draft.freight)), 'freight', '운임은 원 단위 숫자로 적어 주세요.'],
  ];
  const wrong = checks.find(([isWrong]) => isWrong);
  return wrong ? { key: wrong[1], text: wrong[2] } : null;
}

/** 보낼 값. 비운 자수와 운임은 0 으로 보낸다. 돈은 적은 그대로다. */
export function bodyOf(person: Person, draft: Draft) {
  return {
    work_date: draft.date,
    worker_name: person.worker,
    order_id: Number(orderNumber(draft.order)),
    item_name: draft.item.trim(),
    units: Number(readDecimal(draft.units) ?? 0),
    work_amount: readWon(draft.work),
    freight_amount: readWon(draft.freight) ?? 0,
    ...draft.id === null ? {} : { replaces: draft.id },
  };
}
