/** 발송 띠 시험이 함께 쓰는 화면 조각과 답. 이름과 번호는 모두 지어낸 것이다. */

import { ok, type Reply } from './twin';

export const RUN = '[data-naver-bulk-dispatch-run]';
export const RETRY = '[data-naver-dispatch-retry]';

const row = (id: number, cell: string): string =>
  `<tr data-naver-dispatch-row="${id}"><td>홍길동</td><td data-naver-dispatch-state-cell>${cell}</td></tr>`;

const TABLE = `<table><tbody>${row(11, '<span>보낼 수 있음</span>')}${row(12, `<span>실패</span>
  <button type="button" data-naver-dispatch-retry="12">이 집 다시 보내기</button>`)}${row(13, '<span>보낼 수 없음</span>')}</tbody></table>`;

const button = (count: string): string =>
  `<button type="button" data-naver-bulk-dispatch-run ${count}><i class="fas fa-paper-plane"></i> 오늘 3집 네이버 발송처리</button>`;

/** 실측 화면의 띠. */
export function strip(count = 'data-naver-bulk-dispatch-count="3"', status = '<div data-naver-bulk-dispatch-status hidden></div>'): string {
  return `<details class="alert erp-naver-dispatch"><summary>오늘 실측한 네이버 건</summary>${button(count)}${status}${TABLE}</details>`;
}

/** 작업대의 띠. 단추가 머리 줄에 있다. */
export const DESK_STRIP = `<div class="naver-workbench"><details class="wb-ghost wb-bulkdispatch wb-bulkdispatch--ready">
  <summary>${button('data-naver-bulk-dispatch-count="3"')}</summary><div data-naver-bulk-dispatch-status hidden></div>${TABLE}</details></div>`;

/** 어디까지 보냈는지의 답. */
export function state(values: object = {}): Reply {
  return ok({ state: 'partial', sent: 1, count: 2, failed: 0, eligible: 2, last_sent_time: '', day_rows: [], ...values });
}

export const failedRow = (reason: string | null): object => ({ link_id: 12, state: 'failed', failure_reason: reason });
/** 실패한 집이 그대로 남은 답. */
export const stillFailed = (reason: string | null, sent = 0): Reply => state({ failed: 1, sent, day_rows: [failedRow(reason)] });

/** 보낸 것이 잘 안 됐을 때 올 수 있는 답. */
export const REFUSALS: [string, Reply][] = [
  ['까닭을 준 거절', { status: 409, body: { success: false, error: '이미 보냈습니다.' } }],
  ['까닭 없는 거절', { status: 400, body: { success: false } }],
  ['성공이라 적힌 오류', { status: 500, body: { success: true, data: { queued: 1 } } }],
  ['성공이 아닌 200', { body: { success: false, error: '보낼 집이 없습니다.' } }],
  ['로그인 화면', { html: '<title>로그인</title>' }],
  ['빈 답', { body: null }],
  ['끊김', 'cut'],
];
