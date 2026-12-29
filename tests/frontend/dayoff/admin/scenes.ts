/** 휴무 처리 창 시험이 함께 쓰는 화면과 답. */
import type { Reply, Server } from '../../support/server';
import { json } from '../../support/server';
import type { Seen, Watch } from '../../ship_board/watched';
import { sameAsOld } from '../../ship_board/watched';
import { startAdminDayoff } from '../../../../frontend/dayoff/admin/start';

export const READ = 'GET /api/shipment/dayoff';
export const approveOf = (id: string): string => `POST /api/shipment/dayoff/${id}/approve`;
export const rejectOf = (id: string): string => `POST /api/shipment/dayoff/${id}/reject`;

export const BAR = '[data-fdo-admin-bar]';
export const OPEN = '[data-fdo-admin-open]';
export const POP = '[data-fdo-pop]';
export const PAST = '[data-fdo-past]';
export const SEND = '[data-fdo-send-reject]';
export const REASON = '[data-fdo-reason]';
export const approveButton = (id: number): string => `[data-fdo-approve="${id}"]`;
export const rejectButton = (id: number): string => `[data-fdo-reject="${id}"]`;

const PHONE_BAR = `<button type="button" class="fdo-next" data-fdo-admin-bar hidden><b>휴무 신청</b>
  <span>기다리는 신청 <span data-fdo-admin-count>0</span>건</span>›</button>`;
export const PHONE = `<div class="home">${PHONE_BAR}<p class="elsewhere">다른 곳</p></div>`;
export const DESK = `<div class="desk"><button type="button" data-fdo-admin-open data-fdo-settings-url="/erp/shipment-settings?tab=workers&amp;x=1" hidden>
  <span>🌙 휴무 신청</span><span class="fdo-badge fdo-b-wait" data-fdo-admin-count hidden></span></button><p class="elsewhere">다른 곳</p></div>`;
export const NO_PLACE = '<div class="other"><p class="elsewhere">다른 곳</p></div>';

const cells = (days: string[]): string => days
  .map((day) => `<span class="worker-cal-cell${day === '2026-12-29' ? ' is-off' : ''}" data-date="${day}">${day.slice(8)}</span>`).join('');
export const CELLS = cells(['2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30']);
const worker = (name: string, offDates: string): string => `<li><input class="setting-worker-name" value="${name}">
  <input type="hidden" class="setting-worker-off-dates" value="${offDates}"><span class="worker-cal-label">2026-12</span>
  <span class="worker-off-count">휴무 1일</span><div class="worker-cal">${CELLS}</div></li>`;
export const SETTINGS = `<div class="settings"><button type="button" id="tab-workers"></button><div data-fdo-admin-settings hidden></div>
  <ul id="list-construction_workers">${worker(' 홍길동 ', '2026-12-29')}${worker('김철수', '')}<li><span class="worker-off-count">휴무 0일</span></li>
  <li><input class="setting-worker-name" value="이영희"></li></ul><p class="elsewhere">다른 곳</p></div>`;

const month = (total: number, approved: number, asked: number): object => ({ total, approved, this_request: asked });

export const WAITING = [
  {
    id: 21, worker_name: '홍길동', status: 'WAITING', dates: ['2026-12-29', '2026-12-28', '2027-01-04'], memo: '병원 <예약> & 검사', reject_reason: null,
    created_at: '2026-12-08 09:10', month_breakdown: [month(3, 1, 2), month(5, 2, 1)],
    clashes: [{ date: '2026-12-28', count: 3 }, { date: '2027-01-04', count: 1 }],
  },
  {
    id: 22, worker_name: '김철수', status: 'WAITING', dates: ['2026-12-30'], memo: '', reject_reason: null,
    created_at: '2026-12-09 23:59', month_breakdown: [month(3, 2, 1), month(3, 0, 1)], clashes: [],
  },
  { id: 23, worker_name: '이영희', status: 'WAITING', dates: ['2026-12-31', '2026-12-30'], memo: null, created_at: null, month_breakdown: [], month_count: 4 },
];
export const PAST_ONES = [
  { id: 11, worker_name: '홍길동', status: 'APPROVED', dates: ['2026-12-18'], memo: '', reject_reason: null, created_at: '2026-12-01 10:00' },
  { id: 12, worker_name: '김철수', status: 'REJECTED', dates: ['2026-12-20', '2026-12-21'], memo: '여행', reject_reason: '일이 "몰린" 날', created_at: '2026-12-02 10:00' },
  { id: 13, worker_name: '이영희', status: 'REJECTED', dates: ['2026-12-22'], memo: '여행', reject_reason: '', created_at: '2026-12-02 10:00' },
  { id: 14, worker_name: '이영희', status: 'CANCELED', dates: [], memo: '', reject_reason: '남은 글', created_at: '2026-12-03 10:00', decided_at: '2026-12-05 11:00' },
  { id: 15, worker_name: '이영희', status: '모르는 상태', dates: ['2026-12-25'], memo: '', reject_reason: null, created_at: null },
];

/** 서버처럼 묻는 상태에 맞춰 준다. 기다리는 신청을 물어도 다른 상태가 섞여 올 수 있다고 본다. */
export const read = (waiting: object[] = WAITING, more: object = { waiting_count: waiting.length }): Reply => ({ query }) => (
  json({ success: true, data: { requests: query.status === 'ALL' ? [...waiting, ...PAST_ONES] : [...waiting, PAST_ONES[0]], ...more } }));

export interface Play {
  markup: string;
  answers?: (server: Server) => void;
  act: (watch: Watch) => Promise<void>;
}

/** 옛 스크립트와 새 코드에 같은 일을 시켜 견준다. 답을 따로 정하지 않으면 `WAITING` 으로 답한다. */
export function play({ answers, ...rest }: Play): Promise<Seen> {
  return sameAsOld({
    oldScripts: ['static/js/shipment/dayoff-admin-views.js', 'static/js/shipment/dayoff-admin.js'],
    start: startAdminDayoff,
    answers: (server) => {
      server.on(READ, read());
      answers?.(server);
    },
    ...rest,
  });
}

export const sends = (seen: Seen): unknown[] => seen.requests.filter(({ method }) => method === 'POST').map(({ path, body }) => [path, body]);
export const reads = (seen: Seen): (string | undefined)[] => seen.requests.filter(({ method }) => method === 'GET').map(({ query }) => query.status);
export const toast = (html: string | undefined): string | undefined => /role="status">([^<]*)</.exec(html ?? '')?.[1];
/** 화면 조각에서 눈에 보이는 글만 남긴다. */
export function textIn(html: string | undefined, selector: string): string | undefined {
  const page = new DOMParser().parseFromString(html ?? '', 'text/html');
  return page.querySelector(selector)?.textContent?.replace(/\s+/g, ' ').trim();
}
