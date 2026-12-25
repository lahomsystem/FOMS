/** 시공자 휴무 창 시험이 함께 쓰는 화면과 답. */
import type { Reply, Server } from '../../support/server';
import { json } from '../../support/server';
import type { Seen, Watch } from '../../ship_board/watched';
import { sameAsOld } from '../../ship_board/watched';
import { startWorkerDayoff } from '../../../../frontend/dayoff/worker/start';

export const READ = 'GET /api/construction/dayoff';
export const ASK = 'POST /api/construction/dayoff';
export const cancelOf = (id: number): string => `POST /api/construction/dayoff/${id}/cancel`;

export const OPEN = '[data-foms-dayoff-open]';
export const GO = '[data-fdo-go]';
export const day = (iso: string): string => `[data-fdo-d="${iso}"]`;

const WEEK = ['2026-12-17', '2026-12-18', '2026-12-24']
  .map((date) => `<a class="fld-week__day" data-date="${date}"><span class="fld-week__num">${date.slice(8)}</span></a>`).join('');

export const DRAWER = `<div id="erp-mobile-menu-drawer"><button type="button" data-foms-dayoff-open><span>휴무 신청</span>
  <span class="fdo-home-cnt" data-foms-dayoff-wait hidden></span></button></div>`;
export const HOME = `<div class="home">${DRAWER}<div class="fld-week">${WEEK}</div></div>`;
export const NO_BUTTON = `<div class="home"><span data-foms-dayoff-wait hidden></span><div class="fld-week">${WEEK}</div></div>`;

export const REQUESTS = [
  { id: 11, status: 'WAITING', dates: ['2026-12-24', '2026-12-22'], memo: '병원 <예약> & 검사', reject_reason: null, created_at: '2026-12-08 09:10' },
  { id: 12, status: 'APPROVED', dates: ['2026-12-18'], memo: '', reject_reason: null, created_at: '2026-12-01 10:00' },
  { id: 13, status: 'REJECTED', dates: ['2026-12-30'], memo: '여행', reject_reason: '일이 "몰린" 날', created_at: '2026-12-02 10:00' },
  { id: 14, status: 'REJECTED', dates: ['2027-01-03'], memo: '여행', reject_reason: '', created_at: null },
  { id: 15, status: 'CANCELED', dates: ['2026-12-29'], memo: '', reject_reason: null, created_at: '2026-12-02 10:00' },
  { id: 16, status: 'WAITING', dates: ['2027-01-05'], memo: null, reject_reason: null, created_at: '2026-12-09 23:59' },
  { id: 17, status: 'APPROVED', dates: ['2026-11-03', '2026-11-20'], memo: '', reject_reason: null, created_at: '2026-10-20 10:00' },
  { id: 18, status: '모르는 상태', dates: ['2026-12-28'], memo: '', reject_reason: null, created_at: null },
];

/** 오늘은 12월 10일, 17일부터 신청할 수 있다. */
export function info(more: object = {}): object {
  return {
    worker_name: '홍길동', today: '2026-12-10', min_date: '2026-12-17',
    off_dates: ['2026-11-03', '2026-11-20', '2026-12-05', '2026-12-18'],
    month_counts: { '2026-12': { approved: 2, waiting: 2 }, '2026-11': { approved: 2, waiting: 0 } },
    requests: REQUESTS, work_dates: ['2026-12-14', '2026-12-18', '2026-12-21', '2026-12-23'], ...more,
  };
}

export const read = (more: object = {}): Reply => () => json({ success: true, data: info(more) });
/** 휴무가 하나도 없는 달. */
export const EMPTY = { off_dates: [], month_counts: {}, requests: [], work_dates: [] };

export interface Play {
  markup?: string;
  answers?: (server: Server) => void;
  confirms?: boolean;
  act: (watch: Watch) => Promise<void>;
}

/** 옛 스크립트와 새 코드에 같은 일을 시켜 견준다. 답을 따로 정하지 않은 요청은 `info` 로 답한다. */
export function play({ markup = HOME, answers, ...rest }: Play): Promise<Seen> {
  return sameAsOld({
    markup,
    oldScripts: ['static/js/construction/dayoff-sheet.js', 'static/js/construction/dayoff-mine.js'],
    start: startWorkerDayoff,
    answers: (server) => {
      server.on(READ, read());
      answers?.(server);
    },
    ...rest,
  });
}

export const toast = (html: string): string | undefined => /role="status">([^<]*)</.exec(html)?.[1];
