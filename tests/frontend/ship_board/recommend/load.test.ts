/** 추천 창을 열어 나눠 받고 그리는 일이 옛 화면과 같은지 본다. */
import { describe, expect, it, onTestFinished, vi } from 'vitest';
import { cut, delayed, json, page } from '../../support/server';
import { useHandClock } from '../watched';
import { ASK, OPEN, answer, deferred, found, oneEach, openWindow, play, screen, swap, table, target } from './scenes';

useHandClock();

/** 이 컴퓨터의 언어와 상관없이 그 언어의 차례로 견주게 한다. */
function speak(language: string): void {
  const { compare } = new Intl.Collator(language);
  const spy = vi.spyOn(String.prototype, 'localeCompare').mockImplementation(function (this: string, other: string) { return compare(this, other); });
  onTestFinished(() => { spy.mockRestore(); });
}

describe('물어볼 주문', () => {
  it('PC 표의 시공 줄만 다섯 개씩 나눠 묻는다', async () => {
    const seen = await play({ markup: screen(table([1, 2, 3, 4, 5, 6, 7], [90])), answers: (server) => server.on(ASK, oneEach), act: openWindow });
    expect(seen.requests.map(({ body }) => body)).toEqual([
      { order_ids: [1, 2, 3, 4, 5], selected_date: '2026-12-16' },
      { order_ids: [6, 7], selected_date: '2026-12-16' },
    ]);
    expect(seen.html).toContain('조회 완료 (2회 분할 요청)');
  });

  it.each([
    ['ko', [5, 6, 7, 3, 8, 9, 4]],
    ['en', [5, 3, 8, 6, 7, 4, 9]],
  ])('PC 표가 없으면 자리표의 주문을 시공자 · 담당자 · 번호 차례로 묻는다(%s)', async (language, order) => {
    speak(language);
    const rows = [[9, '', 'ㄱ'], [8, 'b', ''], [7, 'b', 'ㄴ'], [6, 'B ', 'ㄴ'], [3, 'b', 'A'], [5, 'a', 'ㄷ'], [0, 'a', ''], 'x', [4, null, null]];
    const seen = await play({ markup: screen(deferred(rows)), answers: (server) => server.on(ASK, oneEach), act: openWindow });
    expect(seen.requests.flatMap(({ body }) => (body as { order_ids: number[] }).order_ids)).toEqual(order);
  });

  it.each(['', '{', '{"a":1}'])('자리표가 %j 이면 묻지 않고 없다고 알린다', async (rows) => {
    const seen = await play({ markup: screen(deferred(rows)), act: openWindow });
    expect(seen.requests).toEqual([]);
    expect(seen.html).toContain('id="shipment-as-rec-empty" class=""');
  });

  it('고른 날이 비었으면 null 을 보낸다', async () => {
    const seen = await play({ markup: screen(table([1]), { date: ' ' }), answers: (server) => server.on(ASK, oneEach), act: openWindow });
    expect(seen.requests[0]?.body).toEqual({ order_ids: [1], selected_date: null });
  });

  it('고칠 권한이 없으면 눌러도 아무 일이 없다', async () => {
    const seen = await play({ markup: screen(table([1]), { canEdit: false }), act: openWindow });
    expect(seen.calls).toEqual([]);
  });

  it('휴대폰 단추로도 연다', async () => {
    const seen = await play({
      markup: screen(`${table([1])}<a href="#x" data-shipment-as-recommend-open><b>열기</b></a>`),
      answers: (server) => server.on(ASK, oneEach),
      act: (watch) => watch.press('[data-shipment-as-recommend-open] b'),
    });
    expect(seen.requests).toHaveLength(1);
  });
});

describe('그리기', () => {
  const draw = (targets: object[], more: object = {}): ReturnType<typeof play> => play({
    markup: screen(table([1, 2])), answers: (server) => server.on(ASK, answer(targets, more)), act: openWindow,
  });

  it('연결된 AS · 추천 · 알림 글을 모두 그린다', async () => {
    const seen = await draw([
      target(1, { message: '좌표 <없음>', linked_as_schedules: [{ as_order_id: 5, as_info_id: null, customer_name: '이영희', applied_date: '2026-12-16' }, { as_order_id: 6, as_info_id: 0 }] }),
      target(2, { recommendations: [] }),
    ]);
    expect(seen.html).toContain('이영희');
    expect(seen.html).toContain('추천 후보가 없거나');
    expect(seen.html).toContain('<li>문 처짐</li>');
  });

  it.each([
    ['이미 넣은 것', { linked_from_shipment_order_id: 3 }],
    ['방문일이 있는 것', { already_scheduled: true }],
    ['빈칸이 많은 것', { as_info_id: null, customer_name: null, address: undefined, current_visit_date: null, score_text: null, will_apply_workers: [], as_timeline_html: '' }],
    ['시공자가 안 온 것', { will_apply_workers: undefined }],
    ['좌표가 없는 것', { lat: undefined }],
    ['좌표가 null 인 것', { lat: null, lng: null }],
    ['좌표가 글자인 것', { lat: '37.10', lng: 'x' }],
  ])('%s', async (_name, more) => {
    const seen = await draw([target(1, { recommendations: [found(11, more), found(12)] })]);
    expect(seen.html).toContain('AS #11');
  });

  it('경고가 있으면 몇 건인지 알린다', async () => {
    const seen = await draw([target(1)], { warnings: ['한도', '날짜'] });
    expect(seen.html).toContain('참고 알림 2건');
  });

  it('추천이 하나도 없으면 없다고 알린다', async () => {
    const seen = await draw([], { warnings: ['한도'] });
    expect(seen.html).toContain('id="shipment-as-rec-empty" class=""');
    expect(seen.html).not.toContain('참고 알림');
  });

  it('다시 열면 앞의 것을 지우고 새로 그린다', async () => {
    const seen = await play({
      markup: screen(table([1])),
      answers: (server) => server.on(ASK, (sent) => answer(server.sentTo(ASK).length > 1 ? [] : [target(1)])(sent)),
      act: async (watch) => { await openWindow(watch); await openWindow(watch); },
    });
    expect(seen.html).not.toContain('AS #901');
  });
});

describe('받는 동안', () => {
  it('첫 묶음이 늦으면 막대가 조금만 차 있다', async () => {
    const seen = await play({
      markup: screen(table([1, 2, 3, 4, 5, 6])),
      answers: (server) => server.on(ASK, (sent) => (sent.body && (sent.body as { order_ids: number[] }).order_ids.length === 1 ? delayed().reply : oneEach(sent))),
      act: openWindow,
    });
    expect(seen.html).toContain('width: 50%');
    expect(seen.html).toContain('추천을 불러오는 중…');
  });

  it.each([
    ['까닭을 적은 거절', () => json({ success: false, message: '권한이 없습니다' }, 403), '오류: 권한이 없습니다'],
    ['까닭 없는 거절', () => json({ success: false }, 500), '오류: HTTP 500'],
    ['200 인데 실패', () => json({ success: false }), '오류: HTTP 200'],
    ['빈 답', () => json(null), '오류: HTTP 200'],
    ['로그인 화면', () => page(200), '오류: '],
    ['끊김', () => cut, '오류: Failed to fetch'],
  ])('%s 이면 알리고 막대를 치운다', async (_name, reply, text) => {
    const seen = await play({ markup: screen(table([1])), answers: (server) => server.on(ASK, reply), act: openWindow });
    expect(seen.html).toContain(text);
    expect(seen.html).toContain('id="shipment-as-rec-progress" class="progress d-none"');
  });

  it('둘째 묶음이 실패하면 받은 것도 그리지 않는다', async () => {
    const seen = await play({
      markup: screen(table([1, 2, 3, 4, 5, 6])),
      answers: (server) => server.on(ASK, (sent) => (server.sentTo(ASK).length > 1 ? json({ success: false }, 500) : oneEach(sent))),
      act: openWindow,
    });
    expect(seen.html).not.toContain('AS #901');
  });

  it('표가 없는 화면으로 바뀌면 다시 받지 않는다', async () => {
    const seen = await play({
      markup: screen(table([1])),
      answers: (server) => server.on(ASK, oneEach),
      act: async (watch) => {
        await openWindow(watch);
        await watch.step(() => {
          swap('<div>다른 화면</div>');
          // 새것은 떠날 때 닫힌 지도 창을 치운다(leave.test.ts). 옛것은 보이지 않게 남긴다.
          document.getElementById('scheduleMapModal')?.remove();
        });
      },
    });
    expect(seen.requests).toHaveLength(1);
  });

  it('창을 띄우는 도구가 아직 없으면 묻지 않는다', async () => {
    const seen = await play({
      markup: screen(table([1])),
      act: async (watch) => { Reflect.deleteProperty(window, 'bootstrap'); await watch.press(OPEN); },
    });
    expect(seen.requests).toEqual([]);
  });
});
