import { describe, expect, it } from 'vitest';

import { board, row, table } from './pieces';
import { cut, expectSame, json, late, page, type Options } from './support';
import { findButton, MAP, SEARCH } from './windows';

const NEARBY = 'GET /api/orders/nearby';
const LINK = 'POST /api/orders/7/as/schedule-link';
const first = { id: 11, type: '시공', date: '2026-12-17', customer_name: '김철수', address: '서울시 중구 <2>', lat: 37.51, lng: 127.12, dist_km: 1.2, score_text: '차량 5분' };
const second = { id: 12, type: '상차', date: '2026-12-15', customer_name: '이영희', address: '서울시 중구 3', lat: null, lng: 'x', dist_km: 0, score_text: '' };
const odd = { id: 13, type: '출고', date: '미정', customer_name: '홍길동', address: '', dist_km: null };
const found = {
  success: true, by_distance: [first, second, odd], by_date: [second, { ...first, date: '2026-12-01' }, odd], by_combined: [first, { ...odd, date: undefined, type: undefined }],
  ref_lat: 37.5, ref_lng: 127.1, search_radius_km: 30,
};
const screen = (button = findButton()): string => board(table(row({ timeline: button })) + SEARCH + MAP);
const OPEN = '.find-schedule-btn';
const PICK = '.js-as-schedule-link[data-ref-order-id="11"]';
const with_ = (answers: Options['answers'], more: Partial<Options> = {}): Options => ({ html: screen(), looseGaps: true, answers: { [NEARBY]: json(found), ...answers }, ...more });
const map: Options['tools'] = (note) => ({
  FOMS_SCHEDULE_MAP: { open: ({ modalEl, ...rest }: { modalEl: Element }) => note('지도', [modalEl.id, rest]) },
});

describe('가까운 일정 찾기', () => {
  it('주소와 자리로 찾아 가까운 차례로 보여 주고, 갈래를 바꾼다', async () => {
    const { log, screens } = await expectSame(with_({}), async ({ press, keep }) => {
      await press(OPEN);
      keep();
      await press('[data-sort="date"]');
      keep();
      await press('[data-sort="combined"] i');
    });
    expect(log[2]).toContain('?address=%EC%84%9C%EC%9A%B8%EC%8B%9C+%EC%A4%91%EA%B5%AC+1&exclude_id=7&lat=37.5&lng=127.1');
    expect(screens[0]).toContain('직선 1.2km');
    expect(screens[1]).toContain('D+0');
    expect(screens[2]).toContain('거리+날짜 최적');
  });

  it('줄 안의 글자 사이 틈도 옛 화면과 같다', async () => {
    let write: (what: string, detail?: unknown) => void = () => undefined;
    const tools: Options['tools'] = (note) => { write = note; return {}; };
    const { log } = await expectSame(with_({}, { tools }), async ({ press }) => {
      await press(OPEN);
      for (const line of document.querySelectorAll('#scheduleSearchResults a > div:first-child > div, #scheduleSearchResults p, #scheduleSearchResults button, #scheduleSearchResults small')) {
        write('글', line.textContent?.replace(/\s+/g, ' ').trim());
      }
    });
    expect(log).toContainEqual(['글', '시공 12월 17일 | 김철수 직선 1.2km']);
  });

  it.each([
    ['자리를 모르는 주문', findButton({ lat: '', lng: '' }), found], ['주소가 없는 주문', findButton({ address: '' }), found],
    ['주소의 자리를 못 찾음', findButton(), { ...found, ref_lat: null, ref_lng: null, search_radius_km: null }],
    ['가까운 차례만 빔', findButton(), { ...found, by_distance: [] }], ['목록이 없는 답', findButton(), { success: true }],
    ['셋 다 빔', findButton(), { ...found, by_distance: [], by_date: [], by_combined: [] }], ['거절', findButton(), { success: false, by_date: [first] }],
  ])('%s', async (_name, button, answer) => {
    const { log } = await expectSame({ html: screen(button), looseGaps: true, answers: { [NEARBY]: json(answer) } }, ({ press }) => press(OPEN));
    expect(log.length).toBeGreaterThan(2);
  });

  it.each([['오류', json({}, 500)], ['로그인 화면', page(200)], ['끊김', cut]])('%s이면 오류라고 적는다', async (_name, answer) => {
    const { screens } = await expectSame({ html: screen(), answers: { [NEARBY]: answer } }, ({ press }) => press(OPEN));
    expect(screens.slice(-1)[0]).toContain('오류가 발생했습니다.');
  });

  it('찾는 동안에는 앞에 찾은 것을 치운다', async () => {
    await expectSame(with_({ [NEARBY]: [json(found), late(500, json(found))] }), async ({ press, put, pass, keep }) => {
      await press(OPEN);
      await put('#scheduleSearchAddr', ' 부산시 1 ');
      await press('#scheduleSearchRetryBtn');
      keep();
      await pass(500);
    });
  });

  it('고친 주소로 찾을 때는 주문의 자리를 보내지 않고, 빈 주소로는 찾지 않는다', async () => {
    const { log } = await expectSame(with_({}), async ({ press, put }) => {
      await press(OPEN);
      await put('#scheduleSearchAddr', '부산');
      await press('#scheduleSearchRetryBtn');
      await put('#scheduleSearchAddr', '  ');
      await press('#scheduleSearchRetryBtn');
    });
    expect(log).toHaveLength(4);
    expect(log[3]).toContain('?address=%EB%B6%80%EC%82%B0&exclude_id=7');
  });

  it('글 칸에서 엔터를 누른다', async () => {
    await expectSame(with_({}), async ({ press, key }) => {
      await press(OPEN);
      await key('#scheduleSearchAddr', 'Enter');
      await key('#scheduleSearchAddr', 'a');
    });
  });
});

describe('찾은 일정에 잇기', () => {
  it('잇고 목록을 다시 받는다', async () => {
    const { log } = await expectSame(with_({ [LINK]: json({ success: true }) }), async ({ press }) => {
      await press(OPEN);
      await press(PICK);
    });
    expect(log[3]).toContainEqual({ action: 'link', ref_order_id: 11 });
    expect(log.slice(-1)[0]).toContain('주소 옮김');
  });

  it.each([true, false])('방문일이 이미 다르면 묻는다(%s)', async (agrees) => {
    const conflict = json({ success: false, code: 'AS_VISIT_CONFLICT', existing_visit_date: '2026-12-20', ref_date: '2026-12-17' }, 409);
    const { log } = await expectSame(with_({ [LINK]: [conflict, json({ success: true })] }, { confirms: [agrees] }), async ({ press }) => {
      await press(OPEN);
      await press(PICK);
    });
    expect(log).toHaveLength(agrees ? 7 : 5);
  });

  it('겹친 날짜를 모르면 고른 일정의 날짜로 묻고, 다시 보낸 것이 거절되면 알린다', async () => {
    await expectSame(with_({ [LINK]: [json({ code: 'AS_VISIT_CONFLICT' }, 409), json({ success: false, message: '권한이 없습니다.' }, 403)] }), async ({ press }) => {
      await press(OPEN);
      await press(PICK);
    });
  });

  it.each([
    ['까닭 있는 거절', json({ success: false, message: '권한이 없습니다.' }, 403)], ['까닭 없는 거절', json({ success: false })],
    ['로그인 화면', page(200)], ['끊김', cut],
  ])('%s이면 그 줄에 까닭을 적고 다시 누를 수 있다', async (_name, answer) => {
    const { log } = await expectSame(with_({ [LINK]: answer }), async ({ press }) => {
      await press(OPEN);
      await press(PICK);
    });
    expect(log).toHaveLength(4);
  });

  it('이어져 있는 일정은 풀 수 있고, 서버가 준 글을 보여 준다', async () => {
    const options = with_({ [LINK]: json({ success: true, message: '방문일은 그대로 두었습니다.' }) }, { html: screen(findButton({ linked: '11' })) });
    const { log, screens } = await expectSame(options, async ({ press, keep }) => {
      await press(OPEN);
      keep();
      await press(PICK);
    });
    expect(screens[0]).toContain('매칭됨');
    expect(log[4]).toContainEqual({ action: 'unlink' });
    expect(log[5]).toContain('경고');
  });

  it.each([
    ['풀지 않겠다고 함', json({ success: true }), [false]], ['풀기 거절', json({ success: false }, 400), [true]], ['풀기 끊김', cut, [true]],
  ])('%s', async (_name, answer, confirms) => {
    await expectSame(with_({ [LINK]: answer }, { html: screen(findButton({ linked: '11' })), confirms }), async ({ press }) => {
      await press(OPEN);
      await press(PICK);
    });
  });

  it('저장이 끝나기 전에 화면을 갈아 끼워도 저장한 것과 옮겨 가는 곳이 같다', async () => {
    await expectSame(with_({ [LINK]: late(500, json({ success: true })) }), async ({ press, swap, pass }) => {
      await press(OPEN);
      await press(PICK);
      await swap(screen());
      await pass(500);
      await press(OPEN);
      await press(PICK);
      await pass(500);
    });
  });
});

describe('지도와 오래된 화면', () => {
  it('찾은 자리와 일정의 자리를 지도에 넘긴다', async () => {
    const { log } = await expectSame(with_({}, { tools: map }), async ({ press }) => {
      await press(OPEN);
      await press('.schedule-map-btn');
    });
    expect(log.slice(-1)[0]).toContain('지도');
  });

  it.each([['떠나는 곳을 모름', { ...found, ref_lat: null }, map], ['지도 스크립트가 없음', found, undefined]])('%s', async (_name, answer, tools) => {
    const { log } = await expectSame({ html: screen(), looseGaps: true, answers: { [NEARBY]: json(answer) }, ...(tools ? { tools } : {}) }, async ({ press }) => {
      await press(OPEN);
      await press('.schedule-map-btn');
    });
    expect(log).toHaveLength(3);
  });
});
