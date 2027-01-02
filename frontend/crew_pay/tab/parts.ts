/**
 * 탭의 조각들이 서로를 부르는 자리.
 * 표와 내역 창처럼 서로 물고 도는 조각은 여기를 거쳐 부른다. main.ts 가 조각을 만들어 끼우고, 아직 끼우지 않은 자리는 아무 일도 하지 않는다.
 */

/** 확인 필요를 열면서 바로 내려갈 카드. 비우면 맨 위부터 보인다. */
export interface IssueTarget {
  worker?: string;
  orderId?: number;
  /** 주문 안의 품목. */
  itemRef?: string;
}

/** 실제로 간 기사님과 금액을 정할 AS 방문 하나. */
export interface VisitTarget {
  day: string;
  orderId: number;
  /** 일정표에 적힌 기사님 칸. */
  slot: string;
  worker?: string;
  entryId?: number;
}

export interface Parts {
  filters: {
    /** 거르기 줄의 칸들을 지금 상태에 맞춘다. */
    sync(): void;
    /** 그 달을 달 보기로 연다. 자료를 다 받아 그린 뒤에 끝난다. */
    showMonth(month: string): Promise<void>;
  };
  totals: { draw(): void };
  table: {
    drawMonth(): void;
    drawYear(): void;
    /** 내역 창이 열린 줄을 짙게 칠한다. */
    markOpen(): void;
  };
  /** 마감 띠. */
  closing: { draw(): void };
  charts: { draw(): void };
  detail: {
    open(workerKey: string): void;
    draw(): void;
    close(): void;
    /** 기사님 문의를 새로 받아 표 위 띠와 열린 창에 보인다. */
    followInquiries(): void;
    /** 고른 문의의 기사님이 그 달 표에 없으면 표 위에 답 적는 상자를 보인다. */
    askWithoutPanel(): void;
    /** 내역 창과 표 머리를 화면 위쪽 줄 바로 밑에 맞춘다. */
    placeTop(): void;
  };
  issues: {
    show(target?: IssueTarget): void;
    /** 건수만 미리 받아 둔다. */
    load(): void;
    hide(): void;
    confirmVisit(target: VisitTarget): void;
  };
  settings: {
    /** 지사 이름을 주면 그 지사의 거점 주소 칸으로 바로 간다. */
    open(branch?: string): void;
  };
}

const nothing = (): void => undefined;

export function emptyParts(): Parts {
  return {
    filters: { sync: nothing, showMonth: () => Promise.resolve() },
    totals: { draw: nothing },
    table: { drawMonth: nothing, drawYear: nothing, markOpen: nothing },
    closing: { draw: nothing },
    charts: { draw: nothing },
    detail: { open: nothing, draw: nothing, close: nothing, followInquiries: nothing, askWithoutPanel: nothing, placeTop: nothing },
    issues: { show: nothing, load: nothing, hide: nothing, confirmVisit: nothing },
    settings: { open: nothing },
  };
}
