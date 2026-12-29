/** 출고팀이 처리할 휴무 신청을 받아 두고, 받아 주기와 안 됨을 보낸다. */
import { send } from '../send';

const ADDRESS = '/api/shipment/dayoff';

/** 한 달에 쉬는 날 수. `total` 은 받은 휴무 · 기다리는 신청 · 이번 신청을 더한 값이다. */
export interface MonthDays {
  total: number;
  approved: number;
  this_request: number;
}

export interface DayoffRequest {
  id: number;
  worker_name: string;
  status: string;
  dates?: string[];
  memo?: string | null;
  reject_reason?: string | null;
  /** 출고 담당이 설정에서 뺀 휴무. */
  canceled_by_shipment?: boolean;
  /** 받아 주거나 취소한 때. */
  decided_at?: string | null;
  created_at?: string | null;
  month_count?: number;
  month_breakdown?: MonthDays[];
  /** 쉬려는 날에 이미 잡힌 시공. */
  clashes?: { date: string; count: number }[];
}

interface Listing {
  requests?: DayoffRequest[];
  waiting_count?: number;
}

export const isWaiting = (request: DayoffRequest): boolean => request.status === 'WAITING';

/** 받지 못했으면 null 이다. */
async function readRequests(status: 'WAITING' | 'ALL'): Promise<Listing | null> {
  try {
    const response = await fetch(`${ADDRESS}?status=${status}`, {
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'XMLHttpRequest', Accept: 'application/json' },
    });
    const answer = await response.json() as { success?: boolean; data?: Listing } | null;
    return answer?.success ? answer.data ?? {} : null;
  } catch (error) {
    console.error('휴무 신청을 받지 못했습니다.', error);
    return null;
  }
}

/** 마지막으로 받은 신청. 첫 화면 줄 · 신청 창 · 설정 칸이 함께 본다. */
export class RequestBook {
  loaded = false;
  waiting: DayoffRequest[] = [];
  /** 지난 신청. 펼치지 않았으면 null 이다. */
  past: DayoffRequest[] | null = null;
  count = 0;
  private askedAt = 0;

  constructor(private readonly afterChange: () => void) {}

  async load(): Promise<void> {
    this.askedAt = Date.now();
    const listing = await readRequests('WAITING');
    this.loaded = listing !== null;
    this.waiting = (listing?.requests ?? []).filter(isWaiting);
    this.count = Number(listing?.waiting_count) || this.waiting.length;
    if (this.past) await this.loadPast();
    this.afterChange();
  }

  async togglePast(): Promise<void> {
    if (this.past) this.past = null;
    else await this.loadPast();
    this.afterChange();
  }

  /** 마지막으로 받기 시작한 뒤 흐른 시간(밀리초). */
  age(): number {
    return Date.now() - this.askedAt;
  }

  find(id: string | null): DayoffRequest | undefined {
    return [...this.waiting, ...this.past ?? []].find((request) => String(request.id) === id);
  }

  private async loadPast(): Promise<void> {
    const listing = await readRequests('ALL');
    this.past = (listing?.requests ?? []).filter((request) => !isWaiting(request));
  }
}

export function sendApprove(id: string): Promise<string | null> {
  return send(`${ADDRESS}/${encodeURIComponent(id)}/approve`, {});
}

export function sendReject(id: string, reason: string): Promise<string | null> {
  return send(`${ADDRESS}/${encodeURIComponent(id)}/reject`, { reason });
}
