/** 시공자의 휴무 정보를 받고, 신청과 취소를 보낸다. */
import { yearMonth } from './days';

const ADDRESS = '/api/construction/dayoff';
const LOAD_FAILED = '휴무 정보를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.';
const SEND_FAILED = '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.';
const DISCONNECTED = '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.';

export interface DayoffRequest {
  id: number;
  status: string;
  dates?: string[];
  memo?: string | null;
  reject_reason?: string | null;
  created_at?: string | null;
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

interface Answer<T> {
  success?: boolean;
  data?: T;
  error?: string;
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
    this.problem = answer.success ? '' : answer.error || LOAD_FAILED;
    this.afterLoad(this.info);
  }
}

async function readInfo(): Promise<Answer<DayoffInfo>> {
  try {
    const response = await fetch(ADDRESS, {
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'application/json' },
    });
    return (await response.json() as Answer<DayoffInfo> | null) ?? {};
  } catch (error) {
    console.error('휴무 정보를 받지 못했습니다.', error);
    return {};
  }
}

/** 보내고, 안 됐으면 화면에 보일 까닭을 돌려준다. 됐으면 null 이다. */
async function send(address: string, body: object): Promise<string | null> {
  try {
    const response = await fetch(address, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const answer = await response.json() as Answer<unknown> | null;
    return answer?.success ? null : answer?.error || SEND_FAILED;
  } catch (error) {
    console.error('휴무 요청을 보내지 못했습니다.', error);
    return DISCONNECTED;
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

/** 한 달의 받은 휴무와 기다리는 신청. 서버가 센 값이 없으면 날짜를 직접 센다. */
export function monthCount(info: DayoffInfo, month: string): { approved: number; waiting: number } {
  const counted = info.month_counts?.[month];
  const inMonth = (dates: string[]): number => dates.filter((date) => yearMonth(date) === month).length;
  return {
    approved: counted?.approved ?? inMonth(info.off_dates ?? []),
    waiting: counted?.waiting ?? inMonth(waitingDates(info)),
  };
}
