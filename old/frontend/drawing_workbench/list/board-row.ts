/** 날짜 판의 줄. 단계마다의 글과, 줄이 서는 칸과 차례, 날짜 글을 맡는다. */

export type Stage = 'WAITING' | 'IN_PROGRESS' | 'RETURNED' | 'TRANSFERRED' | 'FINAL_WAIT' | 'READY' | 'PRODUCTION';

/** 서버가 준 줄. 무엇이 담기는지는 서버의 `board_row` 에 적혀 있다. */
export interface ServerRow {
  id: number;
  /** 고객 이름. */
  c: string;
  /** 영업 담당. */
  sales: string;
  /** 도면 담당. */
  dr: string;
  st: Stage;
  /** AS 차수. AS 가 아니면 0 이다. */
  as: number;
  /** 판에 놓을 날. 지방 주문은 상차일, 시공일이 없는 협력사 주문은 희망일이다. */
  day: string;
  /** 놓을 날이 시공일이 아니면 '상차' 나 '희망일'. */
  sk: string;
  /** 진짜 시공일. */
  bd: string;
  /** 도면 마감. */
  dl: string;
  late: boolean;
  /** 회차 글. */
  r: string;
  /** 파일 수. */
  f: number;
  /** 안 읽은 수. */
  u: number;
  /** 주문이 바뀌었다. */
  chg: boolean;
  /** 저장만 하고 아직 보내지 않은 도면 수. */
  pend: number;
  mine: boolean;
  /** 담당이 아니어도 할 일 단추를 보인다. */
  act?: boolean;
  url: string;
  /** 생산으로 넘긴 날. */
  ho?: string;
}

/** 판이 쓰는 줄. 날짜 글을 날짜로 바꾸고, 보는 사람에 맞춰 표시를 더했다. */
export interface Row extends ServerRow {
  cd: Date | null;
  dlD: Date | null;
  bdD: Date | null;
  /** 아직 담당이 없는 주문. */
  free: boolean;
  lateFlag: boolean;
  /** 찾을 때 견주는 글. */
  hay: string;
}

export interface Meta {
  today?: string;
  weekdays?: string[];
  off_days?: string[];
  production_count?: number;
  role?: string;
  can_assign?: boolean;
}

/** 칸의 차례. 생산 넘김 준비됨은 칸이 따로 없다. */
export const ORDER: Stage[] = ['WAITING', 'IN_PROGRESS', 'RETURNED', 'TRANSFERRED', 'FINAL_WAIT', 'PRODUCTION'];
export const ST: Record<Stage, { k: string; label: string; who: string; team: boolean; btn: string; cls: string }> = {
  WAITING: { k: 'wait', label: '대기중', who: '도면팀 차례 · 담당 정하기', team: true, btn: '담당 지정', cls: 'wait' },
  IN_PROGRESS: { k: 'prog', label: '작업중', who: '도면팀 차례 · 그리기', team: true, btn: '도면 전달', cls: '' },
  RETURNED: { k: 'ret', label: '수정 요청됨', who: '도면팀 차례 · 고쳐서 다시 전달', team: true, btn: '수정 요청 보기', cls: 'ret' },
  TRANSFERRED: { k: 'tra', label: '확정 대기', who: '영업 차례 · 고객 확인 중', team: false, btn: '', cls: '' },
  FINAL_WAIT: { k: 'fin', label: '최종 도면 기다림', who: '도면팀 차례 · 최종 도면 올리기', team: true, btn: '최종 도면 올리기', cls: 'fin' },
  READY: { k: 'rdy', label: '생산 넘김 준비됨', who: '도면팀 차례 · 생산으로 넘기기', team: true, btn: '생산으로 넘기기', cls: 'rdy' },
  PRODUCTION: { k: 'pro', label: '생산 넘어감', who: '생산 차례 · 도면팀 일 끝', team: false, btn: '', cls: '' }
};
export const NEXT: Record<Stage, string> = {
  WAITING: '도면 담당자를 정해 주세요', IN_PROGRESS: '다 그리면 영업에게 보내 주세요', RETURNED: '고친 도면을 다시 보내 주세요',
  TRANSFERRED: '영업이 고객에게 확인받는 중이에요', FINAL_WAIT: '고객 확인이 끝났어요. 최종 도면을 올려 주세요',
  READY: '최종 도면을 다 올렸어요. 생산으로 넘겨 주세요', PRODUCTION: '생산 차례예요. 도면팀 일은 끝났어요'
};
/** 단추를 누른 뒤 아래에 적는 글. 단계는 상세 화면에서만 바꾼다. */
export const MSG: Record<Stage | 'ASSIGN', string> = {
  ASSIGN: '도면 담당자 지정 창을 엽니다.',
  WAITING: '작업실을 엽니다. 담당이 정해지면 그리기를 시작합니다.',
  IN_PROGRESS: '작업실을 엽니다. 다 그리면 [도면 전달]로 영업에게 보냅니다.',
  RETURNED: '작업실을 엽니다. 수정 요청 내용을 보고 도면을 고쳐서 영업에게 다시 보내 주세요.',
  TRANSFERRED: '작업실을 엽니다. 이 단계는 영업이 고객에게 확인받는 중이에요.',
  FINAL_WAIT: '작업실을 엽니다. 최종 도면을 다 올리면 이 칸 맨 위에 \'넘길 준비 됨\' 표시가 붙어요.',
  READY: '작업실을 엽니다. 거기서 [생산으로 넘기기]를 누르면 주문이 생산 단계로 넘어가요.',
  PRODUCTION: '작업실을 엽니다.'
};
/** 지연 표시를 붙이는 단계. 생산 넘김 준비됨은 도면을 다 올려 마감을 지킨 것이라 뺀다. */
const LATE_ST: Partial<Record<Stage, boolean>> = { WAITING: true, IN_PROGRESS: true, RETURNED: true, FINAL_WAIT: true };
const WD = ['일', '월', '화', '수', '목', '금', '토'];
function pad(n: number): string { return String(n).padStart(2, '0'); }

export function iso(d: Date): string { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }

export function parse(s: string | undefined): Date | null {
  if (!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return null;
  const p = s.split('-').map(Number);
  return new Date(p[0]!, p[1]! - 1, p[2]);
}

/** "12/17(목)" */
export function md(d: Date): string { return (d.getMonth() + 1) + '/' + d.getDate() + '(' + WD[d.getDay()] + ')'; }

export function diff(a: Date, b: Date): number { return Math.round((a.getTime() - b.getTime()) / 86400000); }

export function addDays(d: Date, n: number): Date { const x = new Date(d); x.setDate(x.getDate() + n); return x; }

/** 줄이 서는 칸. 생산 넘김 준비됨은 최종 도면 기다림 칸에 선다. */
export function colOf(r: Row): Stage { return r.st === 'READY' ? 'FINAL_WAIT' : r.st; }

/** 한 칸의 카드. 생산으로 넘길 준비가 된 것이 맨 위고, 그다음은 `sortRows` 의 차례다. */
export function colRows(list: Row[], col: Stage): Row[] {
  return list.filter(function (r) { return colOf(r) === col; }).sort(function (a, b) {
    return (Number(b.st === 'READY') - Number(a.st === 'READY')) || sortRows(a, b);
  });
}

/** 도면팀 일이 끝난 주문. */
export function isDone(r: Row): boolean { return r.st === 'PRODUCTION'; }

/** 내 일이 먼저고, 그다음은 마감이 빠른 차례다. */
export function sortRows(a: Row, b: Row): number {
  if (a.mine !== b.mine) return a.mine ? -1 : 1;
  const x = a.dlD ? a.dlD.getTime() : 9e15, y = b.dlD ? b.dlD.getTime() : 9e15;
  return x - y;
}

/** 확정 대기인데 저장만 하고 보내지 않은 도면이 있으면 도면팀이 보낼 차례이므로 '작업중' 으로 본다. */
function stageOf(r: ServerRow): Stage {
  return r.st === 'TRANSFERRED' && !r.as && Number(r.pend) > 0 ? 'IN_PROGRESS' : r.st;
}

export function prepare(rows: ServerRow[], meta: Meta): Row[] {
  const sales = meta.role === 'SALES';
  return (Array.isArray(rows) ? rows : []).filter((r) => r && ST[r.st]).map((r) => {
    const st = stageOf(r);
    return {
      ...r,
      st,
      cd: parse(r.day),
      dlD: parse(r.dl),
      bdD: parse(r.bd),
      mine: !!r.mine && (sales || ST[st].team),
      free: !sales && st === 'WAITING' && !r.dr,
      lateFlag: !!r.late && !!LATE_ST[st],
      hay: [r.c, r.id, r.dr, r.sales].join(' ').toLowerCase(),
    };
  });
}
