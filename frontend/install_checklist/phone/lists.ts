/** 서버가 화면에 적어 둔 체크리스트를 읽고 센다. 같은 집의 값이 첫 화면 카드와 상세에 함께 있어 늘 같이 고친다. */
import { html, type Html } from '../../shell/html';
import type { Spot } from '../paper';

export interface Row extends Partial<Spot> {
  id: string;
  /** 도면 위 번호와 같은 줄 번호. */
  no: number;
  text: string;
  changed: boolean;
  done: boolean;
}

export interface Sheet {
  id: string;
  /** 도면 탭에서 몇 번째 도면인지. */
  no: number;
  /** 크게 보는 도면 주소. */
  view: string;
  rows: Row[];
}

export interface Checklist {
  order_id: number;
  sheets: Sheet[];
  total: number;
  done: number;
  /** 거짓이면 보기만 한다. 권한이 없거나 시공을 마친 집이다. */
  can: boolean;
}

export function listIn(element: HTMLElement): Checklist | null {
  try {
    return JSON.parse(element.dataset.cl ?? '') as Checklist;
  } catch {
    return null; // 값이 깨졌으면 체크리스트가 없는 집처럼 둔다.
  }
}

const holders = (): HTMLElement[] => Array.from(document.querySelectorAll<HTMLElement>('[data-cl]'));

export function listOf(orderId: string | number): Checklist | null {
  for (const element of holders()) {
    const list = listIn(element);
    if (list && String(list.order_id) === String(orderId)) return list;
  }
  return null;
}

/** 화면에 적힌 값을 모두 고친다. */
export function keepList(list: Checklist): void {
  const rows = list.sheets.flatMap((sheet) => sheet.rows);
  list.done = rows.filter((row) => row.done).length;
  for (const element of holders()) {
    if (listIn(element)?.order_id === list.order_id) element.dataset.cl = JSON.stringify(list);
  }
}

export const isPlaced = (row: Row): row is Row & Spot => row.x !== undefined && row.y !== undefined;

export const countDone = (rows: readonly Row[]): number => rows.filter((row) => row.done).length;

export const countText = (total: number, done: number): string => `${total}개 중 ${done}개 확인`;

export function chip(rows: readonly Row[]): Html {
  const done = countDone(rows);
  return html`<em class="${done === rows.length ? 'all' : ''}">${countText(rows.length, done)}</em>`;
}
