/** '내 할 일' 목록(/api/my-tasks)의 모양. 날짜는 YYYY-MM-DD, 시각은 YYYY-MM-DDTHH:MM 이고 모르면 빈 글자다. */

export type ScheduleKind = 'construction' | 'measurement' | 'as';

/** 고객에게 보냈는지: 나갔는지 모름 · 보냄 · 링크만 만듦 · 더 온 도면을 안 보냄 · 실패 · 안 보냄. */
export type ConfirmState = 'unsure' | 'sent' | 'link' | 'append' | 'failed' | 'unsent';

export interface DrawingFile {
  /** 화면에 적는 차례(1부터). */
  no: number;
  /** 저장된 파일의 열쇠. 수정 요청에서 고를 도면을 가리킬 때 쓴다. */
  key: string;
  name: string;
  /** 줄에 보일 작은 그림. PDF 면 PDF 그림이다. */
  thumb: string;
  view: string;
  download: string;
  pdf: boolean;
}

/** 확인할 AS 도면 한 건. */
export interface AsDrawing {
  id: number;
  name: string;
  phone: string;
  /** '1차'. */
  round: string;
  came_at: string;
  /** 부탁한 글. 없으면 빈 글자. */
  what: string;
  visit: string;
  files: DrawingFile[];
  /** 누를 수 있는 일. 비었으면 지정된 담당자가 아니다. */
  can: ('confirm' | 'revise')[];
}

/** 고객 컨펌을 기다리는 주문 한 건. */
export interface Confirm {
  id: number;
  name: string;
  phone: string;
  round: string;
  state: ConfirmState;
  since: string;
  /** 세는 날을 모르면 null. */
  days: number | null;
  /** 세는 시각이 한 시간 안인가. */
  just_now: boolean;
  late: boolean;
  /** 둘째 줄 글. 날수는 들어 있지 않다. */
  sub: string;
  due: string;
  files: DrawingFile[];
  can: ('send' | 'revise' | 'confirm')[];
}

/** 잔금을 다 못 받은 주문 한 건. */
export interface Payment {
  id: number;
  name: string;
  phone: string;
  /** '48만'. */
  amount: string;
  /** 시공일. 시공이 끝난 주문이면 시공한 날이다. */
  due: string;
  item: string;
}

/** 도면팀이 그리고 있는 주문 한 건. */
export interface Waiting {
  id: number;
  name: string;
  days: number | null;
  just_now: boolean;
  /** 무엇을 그리는지: 시공 도면 · AS 도면. */
  kind: 'construction' | 'as';
  /** 시공일. AS 도면이면 AS 방문일이다. */
  due: string;
}

/** 일정 줄에 붙는 딱지: 색과 글. */
export type Tag = ['risk' | 'warn' | 'ok', string];

export interface ScheduleRow {
  date: string;
  kind: ScheduleKind;
  id: number;
  name: string;
  phone: string;
  item: string;
  address: string;
  tags: Tag[];
}

/** 날짜를 아직 못 정한 주문 한 줄. */
export interface UndatedRow {
  kind: ScheduleKind;
  id: number;
  name: string;
  item: string;
  /** 이 자리에서 날짜를 넣을 수 있는가. */
  can_set: boolean;
}

/** 실측한 지 한 달이 넘도록 시공일이 없는 주문 한 건. */
export interface Unplanned {
  id: number;
  name: string;
  phone: string;
  /** 실측한 날. 모르면 빈 글자. */
  measured: string;
  item: string;
}

/** 시공이 안 끝났는데 챙길 담당이 없는 주문 한 건. 관리자에게만 온다. */
export interface Unowned {
  id: number;
  name: string;
  /** 담당 칸에 적힌 이름. 비었으면 빈 글자. */
  manager: string;
  /** 다가오는 시공일이나 마지막으로 지난 시공일. 없으면 빈 글자. */
  due: string;
}

/** 단추에 적는 숫자. */
export interface Counts {
  todo: number;
  /** 늦은 고객 컨펌의 수. */
  late: number;
  /** 시공일이 지났거나 코앞인데 할 일이 남은 주문의 수. */
  risky: number;
}

export interface MyTasks {
  today: string;
  counts: Counts;
  as_drawings: AsDrawing[];
  confirms: Confirm[];
  /** 곧 시공인데 잔금이 남은 주문. */
  payments: Payment[];
  waiting: Waiting[];
  /** 시공일이 지났는데 시공이 안 끝난 주문. */
  overdue: ScheduleRow[];
  /** 시공은 끝났는데 잔금이 남은 주문. */
  unpaid_after: Payment[];
  schedule: ScheduleRow[];
  undated: UndatedRow[];
  unplanned: Unplanned[];
  unowned: Unowned[];
}
