/** 주문 하나를 두고 묻는 것들: 끝났는가, 언제 끝났는가, 누가 가는가. */
import type { Order, Photo, PhotoKind, Row, ViewerOrder } from './types';

const DONE_STATUS = ['CS', 'COMPLETED', 'AS_COMPLETED'];
const AS_STATUS = ['AS_RECEIVED', 'AS_COMPLETED'];

function dayPart(text: string | null | undefined): string {
  return String(text || '').slice(0, 10);
}

export function isDone(order: Order): boolean {
  return DONE_STATUS.includes(order.status) && !order.remake;
}

export function isAsOpen(order: Order): boolean {
  return order.status === 'AS_RECEIVED';
}

export function isAsDone(order: Order): boolean {
  return order.status === 'AS_COMPLETED';
}

/** AS 가 걸린 집이 본 시공을 끝냈는가. main_done 은 기사 대신 사무실에서 완료한 집에 실려 온다. */
export function isConstructionDone(order: Order): boolean {
  return Boolean(order.completed_at || order.main_done);
}

/** 시공을 끝낸 기록이 있는가. AS 만 따로 접수된 집과 재시공 중인 집은 아니다. */
export function hasConstruction(order: Order): boolean {
  if (order.remake) return false;
  return order.status === 'COMPLETED' || order.status === 'CS'
    || (AS_STATUS.includes(order.status) && isConstructionDone(order));
}

/** 끝난 집 줄과 따로, 본 시공일에도 한 줄 더 놓을 집. 끝난 날을 모르는 AS 끝은 이미 본 시공일에 있다. */
export function isRepeatedOnConstructionDay(order: Order): boolean {
  return AS_STATUS.includes(order.status) && hasConstruction(order)
    && !(isAsDone(order) && !order.as_completed_date);
}

/** 본 시공일: 시공일, 없으면 완료를 누른 날. */
export function constructionDay(order: Order): string {
  return dayPart(order.construction_iso) || dayPart(order.completed_at);
}

/** AS 집은 날짜를 본 시공일로 읽도록 표시를 단 사본을 준다. 원본은 AS 줄이 그대로 쓴다. */
export function datedByConstruction(order: Order): Order {
  return AS_STATUS.includes(order.status) ? { ...order, onConstructionDay: true } : order;
}

/** 목록에서 놓일 날. AS 끝은 AS 를 끝낸 날, 그 밖은 본 시공일. */
export function doneDay(row: Row): string {
  if (row.isVisit) return row.visit_date || '';
  if (!row.onConstructionDay && isAsDone(row) && row.as_completed_date) return dayPart(row.as_completed_date);
  return constructionDay(row);
}

/** AS 칸에 놓일 날: 방문 날짜, 없으면 접수한 날. */
export function asDay(order: Order): string {
  return dayPart(order.as_visit_date) || dayPart(order.as_received_date);
}

export function byDoneDayDesc(a: Order, b: Order): number {
  return doneDay(b).localeCompare(doneDay(a)) || b.id - a.id;
}

/** 끝난 날과 시각. 완료를 누른 날이 끝난 날과 다르면 시각은 비운다. */
function doneStamp(order: Order): string {
  const pressedAt = String(order.completed_at || '');
  const day = doneDay(order);
  return `${day} ${pressedAt.slice(0, 10) === day ? pressedAt.slice(11, 16) : ''}`;
}

export function byDoneTime(a: Order, b: Order): number {
  return doneStamp(a).localeCompare(doneStamp(b)) || a.id - b.id;
}

export function firstWorker(order: ViewerOrder): string {
  return order.workers?.[0] || '';
}

/** 목록 한 줄의 시공 기사. 여럿이면 `4명 · 송민규`. */
export function crewName(order: ViewerOrder): string {
  const count = order.workers?.length ?? 0;
  return count > 1 ? `${count}명 · ${firstWorker(order)}` : firstWorker(order);
}

/** AS 에 나가는 기사. 본 시공 기사와 다를 수 있다. */
export function asWorker(order: ViewerOrder): string {
  return (order.as_workers || order.workers || [])[0] || '';
}

export function asText(order: ViewerOrder): string {
  return String(order.as_content_text || '').trim();
}

export function itemsText(order: ViewerOrder): string {
  return order.items_label || order.product_summary || '';
}

/** "영업 아무개". 담당이 없으면 빈 글자. */
export function salesManagerText(order: ViewerOrder): string {
  return order.manager_name && order.manager_name !== '-' ? `영업 ${order.manager_name}` : '';
}

export function allPhotoCount(order: Order): number {
  return (order.photo_count || 0) + (order.as_photo_count || 0);
}

export function photosOf(order: ViewerOrder, kind: PhotoKind): Photo[] {
  return (order.construction_photos || []).filter((photo) => (photo.category || 'construction') === kind);
}

/** 사진 창을 AS 사진으로 열 집인가. 시공을 끝낸 집이면 시공 사진부터 보인다. */
export function firstPhotoKind(order: Order): PhotoKind {
  return isAsOpen(order) && !isConstructionDone(order) ? 'as' : 'construction';
}
