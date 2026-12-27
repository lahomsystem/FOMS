/** 작업실 상세가 심어 둔 주문 자료와, 화면에서 칸을 찾는 짧은 함수. */

export const CONFIG = '#erp-drawing-workbench-config';

/** 참고 파일은 이만큼만 붙일 수 있다. 서버의 한도와 같은 값이고, 올리기 전에 막아 쓰지 않는 파일이 남지 않게 한다. */
export const MAX_REVISION_FILES = 20;

/** 지금 도면 한 장. 마법사에서 그린 도면에만 `sheet_id` 가 있다. */
export interface Drawing {
  key?: string;
  filename?: string;
  sheet_id?: string;
}

export interface Detail {
  orderId: number;
  drawingStatus: string;
  drawings: Drawing[];
  /** 저장소에 바로 올릴 수 있는지. */
  canUploadDirectly: boolean;
  history: unknown;
  assigneeIds: unknown[];
}

interface Config {
  order_id: number;
  drawing_status: string;
  drawing_files: Drawing[];
  use_direct_upload: boolean;
  history_json: unknown;
  current_order_assignee_ids: unknown[];
}

export function readDetail(element: HTMLElement): Detail {
  const config = JSON.parse(element.textContent ?? '') as Config;
  return {
    orderId: Number(config.order_id),
    drawingStatus: String(config.drawing_status),
    drawings: config.drawing_files,
    canUploadDirectly: config.use_direct_upload,
    history: config.history_json,
    assigneeIds: config.current_order_assignee_ids,
  };
}

export function byId<T extends HTMLElement>(id: string): T | null {
  return document.getElementById(id) as T | null;
}

export function all<T extends HTMLElement>(selector: string): T[] {
  return Array.from(document.querySelectorAll<T>(selector));
}

/** 체크한 칸의 값. */
export function checkedValues(selector: string): string[] {
  return all<HTMLInputElement>(`${selector}:checked`).map(({ value }) => value);
}

/** 여러 줄 칸에 적은 글. 앞뒤 빈칸은 뺀다. */
export function noteIn(id: string): string {
  return (byId<HTMLTextAreaElement>(id)?.value ?? '').trim();
}

/** 파일 칸에서 고른 것. */
export function filesIn(id: string): ArrayLike<File> {
  return byId<HTMLInputElement>(id)?.files ?? [];
}

/** 도면 작업실의 이 주문 화면을 `tab` 이 열린 채로 다시 연다. */
export function reopen(orderId: number, tab: 'timeline' | 'requests'): void {
  window.location.href = `/erp/drawing-workbench/${orderId}?tab=${tab}`;
}
