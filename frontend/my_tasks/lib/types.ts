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

/** 오늘 다시 확인할 보류나, 확인할 날이 지난 보류 한 건. */
export interface HoldCheck {
  id: number;
  name: string;
  phone: string;
  item: string;
  /** 보류한 까닭. 모르면 빈 글자. */
  reason: string;
  /** 일부 제품만 보류했으면 그 이름들. */
  only: string[];
  /** 직원이 적은 메모. */
  memo: string;
  check_date: string;
  /** 확인할 날이 지났는가. */
  late: boolean;
  /** 시공일. 미정이면 빈 글자. */
  due: string;
  /** 더 기다리거나 보류를 풀 수 있는가. */
  can: boolean;
}

/** 답을 기다리는 기사님의 시공비 문의 한 건. 회계팀과 관리자에게만 온다. */
export interface PayInquiry {
  /** 문의 번호. 주문 번호가 아니다. */
  id: number;
  worker: string;
  /** 어느 달 시공비인가: '2026-12'. */
  month: string;
  /** 물은 시공일. 달 전체를 물었으면 빈 글자. */
  day: string;
  customer: string;
  item: string;
  /** 기사님이 고른 까닭. */
  reason: string;
  /** 기사님이 적은 글. 없으면 빈 글자. */
  message: string;
  came_at: string;
  /** 그 시공비 줄로 바로 가는 주소. */
  url: string;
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
export type Tag = ['risk' | 'warn', string];

/** 시공일까지 거치는 단계: 실측 · 도면 · 고객컨펌 · 생산 · 시공. */
export type StepKey = 'measure' | 'drawing' | 'confirm' | 'production' | 'build';

export interface Step {
  key: StepKey;
  state: 'done' | 'now' | 'todo';
  /** 끝난 단계는 끝난 날, 실측과 시공은 가기로 한 날. 모르면 빈 글자. */
  day: string;
  /** 시공일에 맞추려면 끝나야 하는 날. 없으면 빈 글자. */
  by: string;
  /** 지금 단계가 며칠 늦었는지. */
  late: number;
  /** 지금 단계에 무엇이 걸려 있는지. */
  note: string;
}

/** 고객 한 줄: 주문이 어디까지 왔는지. 고객 컨펌 단추는 같은 번호의 Confirm 을 본다. */
export interface Build {
  id: number;
  name: string;
  phone: string;
  item: string;
  address: string;
  /** 시공일. 미정이면 빈 글자. */
  due: string;
  /** 시공일 뒤에 또 시공하러 가는 날. */
  also: string[];
  /** 시공이 코앞인가. */
  soon: boolean;
  /** '48만'. 남은 잔금이 없으면 빈 글자. */
  balance: string;
  steps: Step[];
  /** 이 자리에서 [실측 완료]를 누를 수 있는가. */
  can_measure: boolean;
  /** 이 자리에서 시공일을 넣을 수 있는가. */
  can_set: boolean;
}

/** 실측 · AS 일정이나, 시공일이 지났는데 안 끝난 주문 한 줄. */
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

/** AS 방문일을 아직 못 정한 주문 한 줄. */
export interface UndatedRow {
  kind: ScheduleKind;
  id: number;
  name: string;
  item: string;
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
  /** 늦은 고객 컨펌과, 확인할 날이 지난 보류의 수. */
  late: number;
  /** 지금 단계가 늦은 주문의 수. */
  risky: number;
}

export interface MyTasks {
  today: string;
  counts: Counts;
  as_drawings: AsDrawing[];
  confirms: Confirm[];
  /** 곧 시공인데 잔금이 남은 주문. */
  payments: Payment[];
  /** 다시 확인할 날이 된 보류. */
  holds: HoldCheck[];
  pay_inquiries: PayInquiry[];
  waiting: Waiting[];
  /** 시공일이 잡힌 주문. 시공일이 빠른 순이다. */
  builds: Build[];
  /** 시공일이 없는 주문. */
  unbuilt: Build[];
  /** 시공일이 지났는데 시공이 안 끝난 주문. */
  overdue: ScheduleRow[];
  /** 시공은 끝났는데 잔금이 남은 주문. */
  unpaid_after: Payment[];
  /** 실측 · AS 일정. */
  schedule: ScheduleRow[];
  undated: UndatedRow[];
  unplanned: Unplanned[];
  unowned: Unowned[];
}
