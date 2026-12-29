/** 시공자의 휴무 정보를 받고, 신청과 취소를 보낸다. */
import { reasonText } from '../../shell/api';
import { yearMonth } from '../days';
import { send } from '../send';

const ADDRESS = '/api/construction/dayoff';
const LOAD_FAILED = '휴무 정보를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.';

export interface DayoffRequest {
  id: number;
  status: string;
  dates?: string[];
  memo?: string | null;
  reject_reason?: string | null;
  created_at?: string | null;
  /** 받아 주거나 취소한 때. */
  decided_at?: string | null;
  /** 출고 담당이 설정에서 뺀 휴무. */
  canceled_by_shipment?: boolean;
}

export interface DayoffInfo {
  today?: string;
  /** 이날부터 신청할 수 있다. */
  min_date?: string;
  off_dates?: string[];
  work_dates?: string[];
  month_counts?: Record<string, { approved?: number; waiting?: number }>;
  requests?: DayoffRequest[];
}

interface Answer {
  success?: boolean;
  data?: DayoffInfo;
  /** 대개 글자지만, 서버 오류 때는 묶음(code · message)이 온다. */
  error?: unknown;
}

/** 서버에서 마지막으로 받은 휴무 정보. 신청 창 · 내 휴무 · 첫 화면의 표시가 함께 본다. */
export class DayoffBook {
  info: DayoffInfo | null = null;
  /** 받지 못한 까닭. 받았으면 빈 글자다. */
  problem = '';

  constructor(private readonly afterLoad: (info: DayoffInfo | null) => void) {}

  async load(): Promise<void> {
    const answer = await readInfo();
    this.info = answer.success ? answer.data ?? {} : null;
    this.problem = answer.success ? '' : reasonText(answer.error) || LOAD_FAILED;
    this.afterLoad(this.info);
  }
}

async function readInfo(): Promise<Answer> {
  try {
    const response = await fetch(ADDRESS, {
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'application/json' },
    });
    return (await response.json() as Answer | null) ?? {};
  } catch (error) {
    console.error('휴무 정보를 받지 못했습니다.', error);
    return {};
  }
}

export function sendRequest(dates: readonly string[], memo: string): Promise<string | null> {
  return send(ADDRESS, { dates, memo });
}

export function sendCancel(id: string): Promise<string | null> {
  return send(`${ADDRESS}/${encodeURIComponent(id)}/cancel`, {});
}

export function waitingDates(info: DayoffInfo): string[] {
  return (info.requests ?? []).filter((request) => request.status === 'WAITING').flatMap((request) => request.dates ?? []);
}

/** 기다리는 신청은 언제나, 받은 휴무는 오늘부터의 날만 취소할 수 있다. 지난 휴무는 이미 쉰 날이라 남는다. */
export function canCancel(request: DayoffRequest | null, date: string, info: DayoffInfo): boolean {
  return request?.status === 'WAITING' || (request?.status === 'APPROVED' && date >= (info.today ?? ''));
}

/** 그날이 든 신청 가운데 취소할 수 있는 것. */
export function requestOn(date: string, info: DayoffInfo): DayoffRequest | undefined {
  return info.requests?.find((request) => canCancel(request, date, info) && request.dates?.includes(date));
}

/** 한 달의 받은 휴무와 기다리는 신청. 서버가 센 값이 없으면 날짜를 직접 센다. */
export function monthCount(info: DayoffInfo, month: string): { approved: number; waiting: number } {
  const counted = info.month_counts?.[month];
  const inMonth = (dates: string[]): number => dates.filter((date) => yearMonth(date) === month).length;
  return {
    approved: counted?.approved ?? inMonth(info.off_dates ?? []),
    waiting: counted?.waiting ?? inMonth(waitingDates(info)),
  };
}
