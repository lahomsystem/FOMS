/** 작업대 화면 시험이 함께 쓰는 답과 화면 조각. 이름과 번호는 모두 지어낸 것이다. */

import { same, type Reply, type Setup, type Side } from './twin';

export const HOME = '/admin/naver-ingest/';
export const PAGE = `GET ${HOME}triage`;
export const STATE = `GET ${HOME}triage/fulfillment-state`;

export const ok = (data: unknown): Reply => ({ body: { success: true, data } });
export const QUEUED = ok({ rev: 'a', err_at: '', sync_at: '1' });
export const page = (html: string): Reply => `<html><body><div class="naver-workbench">${html}</div></body></html>`;

/** 네이버까지 갔다가 다시 읽어 온 것. */
export const DONE: Reply[] = [ok({ rev: 'a', sync_at: '1' }), ok({ rev: 'b', sync_at: '2' })];

/** 보낸 것이 잘 안 됐을 때 올 수 있는 답. */
export const REFUSALS: [string, Reply][] = [
  ['까닭을 준 거절', { status: 409, body: { success: false, error: '이미 보냈습니다.' } }],
  ['까닭 없는 거절', { status: 400, body: { success: false } }],
  ['로그인 화면', { status: 200, html: '<title>로그인</title>' }],
  ['서버 오류', { status: 500, html: '<title>오류</title>' }],
  ['빈 답', { body: null }],
  ['끊김', 'cut'],
];

function rowOf(id: number, name: string, count: number): string {
  return `<div class="wb-rowbox"><input type="checkbox" class="wb-pick" data-group-id="${id}" data-count="${count}" data-name="${name}">
    <a class="wb-row" ${id === 11 ? 'aria-current="true"' : ''} data-link-id="${id}" href="?link_id=${id}"><span class="wb-row__name">${name}</span></a></div>`;
}

/** 줄 셋과 옆 창. `inside` 는 옆 창에, `after` 는 그 뒤에 들어간다. */
export function desk(inside: string, after = ''): string {
  return `<div id="wb-queue">${rowOf(11, '홍길동', 2)}${rowOf(12, '김철수', 3)}${rowOf(13, '이영희', 1)}</div>
    <section id="wb-pane" tabindex="-1"><p id="wb-pane-ack"></p>${inside}</section>${after}`;
}

export const modal = (id: string, inside: string): string => `<div class="modal show" id="${id}">${inside}</div>`;

/** 단추 하나를 답마다 눌러 본다. 잘된 것은 끝날 때까지 기다린다. 새 쪽이 한 일을 답마다 돌려준다. */
export async function pressEach(html: string, route: string, press: (side: Side) => Promise<void>,
  good: Reply = QUEUED, more: Partial<Setup> = {}): Promise<Record<string, string[]>> {
  const seen: Record<string, string[]> = {};
  for (const [name, reply] of [['잘됨', good], ...REFUSALS] as [string, Reply][]) {
    seen[name] = await same({
      html, ...more, answers: { [route]: reply, [STATE]: DONE, [PAGE]: page(html), ...more.answers },
    }, async (side) => { await press(side); await side.wait(6000); });
  }
  return seen;
}

/** 서버에 보낸 것만. 답을 물으러 간 것은 뺀다. */
export function posts(seen: string[]): string[] {
  return seen.filter((line) => line.startsWith('요청 POST')).map((line) => line.replace(/^요청 POST /, '').replace(/ \{"Content-Type".*$/, ''));
}
