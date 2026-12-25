/**
 * 완료 확인 창의 '오늘 끝낸 제품' 목록. 한 주문을 여러 날에 나눠 시공할 때 오늘 끝낸 제품만 골라 끝낸다.
 * 태블릿 · 폰의 완료 준비 창과 PC 의 완료 창이 함께 쓴다. 나눠 시공하지 않는 주문이면 아무것도 그리지 않는다.
 */

import { getReply } from '../../shell/api';
import { toast } from '../../shell/shared-scripts';
import { splitRow, visitDate } from './visit-day';
import { CHECK_SEL, FAILED, LOADING, SECTION_SEL, removeVisitItems, renderItems, renderLoading, renderRetry } from './visit-rows';
import type { VisitItem } from './visit-rows';

export { removeVisitItems };

/** 일부만 끝냈다는 알림을 읽을 시간. 이만큼 기다렸다가 화면을 새로 연다. */
export const TOAST_WAIT_MS = 1200;

interface VisitList {
  /** 나눠 시공하는 주문인가. */
  split?: boolean;
  items?: VisitItem[];
}

/** 완료 요청의 답에서 이 목록이 보는 칸. */
interface CompleteAnswer {
  code?: unknown;
  mode?: unknown;
  remaining_summary?: unknown;
}

/** 남은 제품. 나눠 시공하지 않으면 빈 목록이고, 읽지 못했으면 null 이다. */
async function load(orderId: string): Promise<VisitItem[] | null> {
  const url = `/api/orders/${encodeURIComponent(orderId)}/construction/visit-items?date=${encodeURIComponent(visitDate(orderId))}`;
  const reply = await getReply<VisitList>(url, () => '', '');
  if (!reply.ok) return null;
  const { split, items } = reply.data;
  return split && Array.isArray(items) ? items : [];
}

/**
 * 목록을 읽어 `anchorOf` 가 주는 자리 뒤에 그린다. 그린 것이나 고른 것이 바뀔 때마다 `onChange` 를 부른다.
 * 읽는 사이 창이 닫히거나 다른 주문으로 바뀌면(`stillOpen` 이 거짓) 늦게 온 답을 버린다.
 */
export async function mountVisitItems(
  host: HTMLElement, anchorOf: () => Element | null, orderId: string, stillOpen: () => boolean, onChange: () => void,
): Promise<void> {
  removeVisitItems(host);
  if (!splitRow(orderId)) {
    onChange();
    return;
  }
  renderLoading(host, anchorOf());
  onChange();
  const items = await load(orderId);
  if (!stillOpen()) return;
  if (!items) renderRetry(host, anchorOf(), () => { void mountVisitItems(host, anchorOf, orderId, stillOpen, onChange); });
  else if (items.length) renderItems(host, anchorOf(), items, onChange);
  else removeVisitItems(host);
  onChange();
}

/** 읽는 중이거나 읽지 못한 자리인가. */
function isUnread(section: Element): boolean {
  return section.hasAttribute(FAILED) || section.hasAttribute(LOADING);
}

/** 고를 수 있는 칸. 목록이 없으면 null 이다. */
function boxes(host: HTMLElement): HTMLInputElement[] | null {
  const section = host.querySelector(SECTION_SEL);
  if (!section || isUnread(section)) return null;
  return Array.from(section.querySelectorAll<HTMLInputElement>(CHECK_SEL));
}

/** 고른 제품의 번호. 목록이 없으면 null 이다. */
function pickedRefs(host: HTMLElement): string[] | null {
  return boxes(host)?.filter((box) => box.checked).map((box) => box.value) ?? null;
}

function unpickedCount(host: HTMLElement): number {
  return (boxes(host) ?? []).filter((box) => !box.checked).length;
}

/** 완료 단추를 막아야 하나. 목록을 아직 못 읽었거나 하나도 고르지 않았을 때다. */
export function visitBlocked(host: HTMLElement): boolean {
  const section = host.querySelector(SECTION_SEL);
  if (!section) return false;
  return isUnread(section) || !pickedRefs(host)?.length;
}

/** 이대로 끝내면 남는 제품이 있나. */
export function leavesRemaining(host: HTMLElement): boolean {
  return unpickedCount(host) > 0;
}

/** 완료 단추에 적을 글. 남는 제품이 없으면 `fallback` 이다. */
export function visitButtonLabel(host: HTMLElement, fallback: string): string {
  const left = unpickedCount(host);
  return left ? `오늘 시공 끝 — 남은 제품 ${left}개` : fallback;
}

/** 완료 요청 본문에 고른 제품과 방문 날을 더해 돌려준다. 목록이 없으면 그대로 돌려준다. */
export function extendVisitBody(host: HTMLElement, orderId: string, body: Record<string, unknown>): Record<string, unknown> {
  const refs = pickedRefs(host);
  if (refs) {
    body.done_item_uids = refs;
    body.visit_date = visitDate(orderId);
  }
  return body;
}

/** 목록을 연 뒤에 제품이나 기록이 바뀌어 거절당했나. 그러면 목록을 다시 읽어야 한다. */
export function isStaleVisit(payload: unknown): boolean {
  return (payload as CompleteAnswer | null | undefined)?.code === 'VISIT_ITEMS_STALE';
}

/** 일부만 끝낸 답이면 알림을 띄우고 true 를 돌려준다. `payload` 는 답의 `data` 칸이다. */
export function notifyVisit(payload: unknown): boolean {
  const answer = payload as CompleteAnswer | null | undefined;
  if (answer?.mode !== 'visit') return false;
  toast(`오늘 시공 끝${answer.remaining_summary ? ` — 남은 시공 ${String(answer.remaining_summary)}` : ''}`);
  return true;
}
