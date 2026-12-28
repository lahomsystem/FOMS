/** 지도를 부르고 거르고 다시 확인하는 일이 옛 스크립트와 같은 화면 · 같은 요청을 내는지 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cut, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { both } from './support/old-page';
import type { Hand, Neighbours, Scene, Seen, Step } from './support/old-page';

const neighbours = vi.hoisted((): Neighbours => ({ log: () => {}, usable: true, active: true, drawn: true }));

vi.mock('../../../frontend/site_map/kakao/map', () => ({
  isUsable: () => neighbours.usable,
  isActive: () => neighbours.active,
  warm: (key: string) => neighbours.log('warm', key),
  render: async (_box: unknown, pins: unknown, options: object) => {
    neighbours.log('render', pins, Object.values(options).map((value) => typeof value));
    return neighbours.drawn;
  },
  updateMarkers: (_box: unknown, pins: unknown) => neighbours.log('updateMarkers', pins),
}));
vi.mock('../../../frontend/site_map/page/order-list', () => ({ updateOrderList: (orders: unknown) => neighbours.log('목록', orders) }));
vi.mock('../../../frontend/site_map/page/manager-edit', () => ({ setMapManagers: (names: unknown) => neighbours.log('담당자', names) }));
vi.mock('../../../frontend/site_map/phone-sheet/detail', () => ({ closeOrderDetail: () => neighbours.log('상세 닫기') }));

const DATA = 'GET /api/map_data';
const DRAWN = 'GET /api/generate_map';
const DAY = '2026-01-05';
const order = (id: number, status = 'success') => ({ id, customer_name: '홍길동', conversion_status: status, latitude: 37.5, longitude: 127 });
const listOf = (...orders: object[]): Reply => () => json({ success: true, data: [order(1)], orders });
const READY = listOf(order(1));
const WAITING = listOf(order(1), order(2, 'pending'));
const LEGEND = '<iframe></iframe><p>지도</p>';
const drawn = (...orders: object[]): Reply => () => json({ success: true, map_html: LEGEND, orders });
const wait = (ms: number): Step => () => vi.advanceTimersByTimeAsync(ms);

beforeEach(() => {
  vi.useFakeTimers();
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  document.body.replaceChildren();
});

const isNames = (what: unknown): boolean => Array.isArray(what) && what[0] === '담당자';

/** 옛것과 같은지 보고 새것이 한 일을 돌려준다. */
async function same(scene: Scene, steps: readonly Step[] = []): Promise<Seen[]> {
  const { old, fresh } = await both(neighbours, scene, steps);
  // 옛 스크립트는 담당자 목록을 안에 담아 두어 밖에서 볼 수 없으니, 새것이 넘긴 이름은 따로 본다.
  fresh.forEach((seen) => { expect(seen.happened.splice(seen.happened.findIndex(isNames), 1)).toEqual([['담당자', ['홍길동', '김철수']]]); });
  expect(fresh).toEqual(old);
  return fresh;
}
const last = <T>(list: readonly T[]): T => list[list.length - 1] as T;
const banner = (seen: Seen): string => /<div id="geocode-poll-banner".*?<\/span>/.exec(seen.html)?.[0] ?? '';

describe('처음 열 때', () => {
  it.each([
    ['', 'date":"2026-01-05","status":"ALL"', '2026-01-05 - 모든 상태 주문 지도'],
    ['date=2026-02-03&status=DRAWING&manager=홍길동&q=가람', '"status":"DRAWING","manager":"홍길동","q":"가람"', '2026-02-03 - 도면 주문 지도 / 담당자: 홍길동 / 검색: "가람"'],
    ['dashboard=measurement&status=DRAWING&mine=1', '"status":"ALL","dashboard":"measurement","mine":"1"', '2026-01-05 - 모든 상태 주문 지도'],
    ['dashboard=shipment&date=2026-02-03&o=11.12', '"o":"11.12"', '2026-02-03 출고 위치 지도'],
    ['dashboard=as&bucket=pending&avail_days=weekend', '"status":"ALL","bucket":"pending"', 'AS 미완료 주문 지도 - 미결'],
    ['status=모르는값&search=나래', '"q":"나래"', '2026-01-05 - 모든 상태 주문 지도 / 검색: "나래"'],
  ])('주소의 값대로 칸을 채우고 지도를 부른다 (%s)', async (query, asked, title) => {
    const seen = last(await same({ query, replies: { [DATA]: READY, [DRAWN]: drawn(order(1)) } }));
    expect(last(seen.asked)).toContain(asked);
    expect(seen.title).toBe(title);
    expect(seen.happened).toContainEqual(['warm', 'test-key']);
  });

  it('미리 보낸 요청이 같은 주소면 그 답을 한 번만 쓴다', async () => {
    const url = `/api/map_data?enqueue=1&date=${DAY}&status=ALL`;
    const seen = await same({ early: { url, answer: { success: true, data: [], orders: [order(9)] } }, replies: { [DATA]: READY } },
      [(hand) => hand.click('reload')]);
    expect(seen.map((one) => one.asked.filter((line) => line.includes('map_data')).length)).toEqual([0, 1]);
  });

  it('미리 보낸 요청의 주소가 다르면 새로 부른다', async () => {
    const seen = last(await same({ early: { url: '/api/map_data?enqueue=1', answer: { success: false } }, replies: { [DATA]: READY } }));
    expect(seen.asked.filter((line) => line.includes('map_data'))).toHaveLength(1);
  });
});

describe('지도를 못 그릴 때', () => {
  it.each<[string, Reply, string]>([
    ['거절', () => json({ success: false, error: '권한이 없습니다.' }, 403), '권한이 없습니다.'],
    ['까닭 없는 거절', () => json({ success: false }), '지도를 로드할 수 없습니다.'],
    ['오류 화면', () => page(500), '서버 연결 오류가 발생했습니다.'],
    ['끊김', () => cut, '서버 연결 오류가 발생했습니다.'],
  ])('까닭과 다시 시도 단추를 보이고 목록을 비운다 (%s)', async (_name, reply, text) => {
    const scenes: Scene[] = [{ replies: { [DATA]: reply } }, { folium: true, replies: { [DRAWN]: reply } }];
    for (const scene of scenes) {
      const seen = await same(scene, [(hand) => { hand.server.on(DATA, READY); hand.server.on(DRAWN, drawn(order(1))); }, (hand) => hand.click('reload')]);
      expect(seen[0]?.html).toContain(text);
      expect(last(seen[0]?.happened ?? [])).toEqual(['목록', []]);
      expect(last(last(seen).happened)).toEqual(['목록', [order(1)]]);
    }
  });

  it('까닭이 묶음으로 와도 글로 보인다', async () => {
    const reply: Reply = () => json({ success: false, error: { code: 'X', message: '지도 자료가 없습니다.' } });
    const scenes: Scene[] = [{ replies: { [DATA]: reply } }, { folium: true, replies: { [DRAWN]: reply } }];
    for (const scene of scenes) {
      const { old, fresh } = await both(neighbours, scene, []);
      expect(last(old).html).toContain('[object Object]');
      expect(last(fresh).html).toContain('지도 자료가 없습니다.');
    }
  });

  it('카카오를 못 받으면 서버가 만든 지도를 부른다', async () => {
    const seen = last(await same({ query: 'dashboard=shipment&o=11.12&manager=홍길동', kakaoFails: true, replies: { [DATA]: READY, [DRAWN]: drawn(order(1)) } }));
    expect(last(seen.asked)).toContain('generate_map');
    expect(last(seen.asked)).not.toContain('"o"');
    expect(seen.html).toContain('<p>지도</p>');
  });

  it('오류 글에 든 태그는 글자로 보인다', async () => {
    const { fresh } = await both(neighbours, { replies: { [DATA]: () => json({ success: false, error: '<b>굵게</b>' }) } });
    expect(last(fresh).html).toContain('&lt;b&gt;굵게&lt;/b&gt;');
  });
});

it('서버가 만든 지도에서 색 설명과 작은 지도를 치운다', async () => {
  const fill: Step = () => {
    const box = document.querySelector('iframe') as HTMLIFrameElement;
    const inside = document.implementation.createHTMLDocument();
    inside.body.innerHTML = '<div style="position: fixed; bottom: 50px; left: 50px">색</div><div style="left: 50px">남음</div><i class="leaflet-control-minimap"></i>';
    Object.defineProperty(box, 'contentDocument', { value: inside });
  };
  const report: Step = () => neighbours.log('틀 안', document.querySelector('iframe')?.contentDocument?.body.innerHTML);
  const seen = last(await same({ folium: true, replies: { [DRAWN]: drawn(order(1)) } }, [fill, wait(200), report, wait(600)]));
  expect(last(seen.happened)).toEqual(['틀 안', '<div style="left: 50px">남음</div>']);
});

it.each([false, true])('AS 지도는 잘린 것과 가능시간을 적지 않은 건수를 알린다 (서버 지도 %s)', async (folium) => {
  const summary = { limit_truncated: true, availability_unknown_excluded: 3 };
  const reply: Reply = () => json({ success: true, data: [], orders: [order(1)], map_html: LEGEND, limit_truncated: true, summary, snapshot: { summary } });
  const none: Reply = () => json({ success: true, data: [], orders: [order(1)], map_html: LEGEND });
  const seen = await same({ query: 'dashboard=as', folium, replies: { [DATA]: reply, [DRAWN]: reply } },
    [(hand) => { hand.server.on(DATA, none); hand.server.on(DRAWN, none); hand.click('reload'); }]);
  expect(seen[0]?.html).toContain('가능시간 미기입 3건 제외');
});

describe('좌표를 찾는 중인 주문이 있을 때', () => {
  it('간격을 넓혀 가며 다시 받고, 끝까지 못 찾으면 알린다', async () => {
    const seen = await same({ replies: { [DATA]: WAITING } }, [1500, 3000, 6000, 12000, 20000, 60000].map(wait));
    expect(banner(seen[0] as Seen)).toContain('1건 남음 (1.5초 후 갱신)');
    expect(seen.map((one) => one.asked.filter((line) => line.includes('map_data')).length)).toEqual([1, 2, 3, 4, 5, 6, 6]);
    expect(banner(last(seen))).toContain('일부 주소가 변환되지 않았습니다.');
  });

  it('카카오 지도는 핀만 바꾸고, 다 찾으면 배너를 치운다', async () => {
    const seen = last(await same({ replies: { [DATA]: WAITING } },
      [(hand) => hand.server.on(DATA, listOf(order(1), order(2))), wait(1500), wait(60000)]));
    expect(last(seen.happened)).toEqual(['updateMarkers', [order(1)]]);
    expect(banner(seen)).toContain('data-shown="none"');
  });

  it('새로 찾은 것이 있는 회차는 횟수로 세지 않는다', async () => {
    let left = 9;
    const oneByOne: Reply = (sent) => {
      left = sent.query['enqueue'] ? 9 : left - 1;
      return json({ success: true, data: [], orders: Array.from({ length: 9 }, (_, i) => order(i, i < left ? 'pending' : 'success')) });
    };
    const seen = last(await same({ replies: { [DATA]: oneByOne } }, Array.from({ length: 9 }, () => wait(1500))));
    expect(seen.asked.filter((line) => line.includes('map_data'))).toHaveLength(10);
  });

  it.each([['회차', 0], ['걸린 시간', 300000]])('끝없이 기다리지 않는다 (%s)', async (_name, jump) => {
    let turn = 0;
    // 하나를 찾을 때마다 하나가 새로 기다린다.
    const endless: Reply = (sent) => {
      turn = sent.query['enqueue'] ? 0 : turn + 1;
      return json({ success: true, data: [], orders: [order(turn), order(turn + 1, 'pending')] });
    };
    const later: Step = () => { vi.setSystemTime(Date.now() + jump); };
    const seen = last(await same({ replies: { [DATA]: endless } }, [later, wait(1500 * 130)]));
    expect(banner(seen)).toContain('일부 주소가 변환되지 않았습니다.');
    expect(seen.asked.filter((line) => line.includes('map_data'))).toHaveLength(jump ? 2 : 121);
  });

  it('서버가 만든 지도는 새로 찾은 것이 있으면 통째로 다시 부른다', async () => {
    const seen = last(await same({ folium: true, replies: { [DRAWN]: drawn(order(2, 'pending')), [DATA]: listOf(order(2)) } }, [wait(1500)]));
    expect(seen.asked.filter((line) => line.includes('generate_map'))).toHaveLength(2);
  });

  it('핀만 오면 기다리던 주문에 좌표를 채운다', async () => {
    const pins: Reply = () => json({ success: true, data: [{ id: 2, latitude: 1, longitude: 2 }] });
    const seen = last(await same({ replies: { [DATA]: WAITING } }, [(hand) => hand.server.on(DATA, pins), wait(1500)]));
    expect(seen.happened).toContainEqual(['목록', [order(1), { ...order(2), latitude: 1, longitude: 2 }]]);
  });

  it.each<[string, Reply]>([['거절', () => json({ success: false })], ['끊김', () => cut]])('다시 받지 못하면 조용히 그만둔다 (%s)', async (_name, reply) => {
    const seen = last(await same({ replies: { [DATA]: WAITING } }, [(hand) => hand.server.on(DATA, reply), wait(1500), wait(60000)]));
    expect(banner(seen)).toContain('data-shown="none"');
  });

  it('배너를 닫으면 그만둔다', async () => {
    const seen = last(await same({ replies: { [DATA]: WAITING } }, [(hand) => hand.click('stop-poll'), wait(60000)]));
    expect(seen.asked.filter((line) => line.includes('map_data'))).toHaveLength(1);
  });
});

describe('칸과 단추', () => {
  const enter = (id: string, key: string): Step => (hand: Hand) => hand.key(id, { key });

  it('칸을 바꾸면 다시 받고, 다른 날짜에는 출고 번호를 보내지 않는다', async () => {
    const seen = await same({ query: 'dashboard=shipment&o=11.12', replies: { [DATA]: READY } }, [
      (hand) => hand.type('date-filter', '2026-03-04', 'change'), (hand) => hand.type('status-filter', 'DRAWING', 'change'),
      (hand) => hand.type('manager-filter', ' 김철수 ', 'change'), (hand) => hand.type('map-search-input', '가람', 'input'),
      enter('map-search-input', 'a'), enter('map-search-input', 'Enter'), enter('manager-filter', 'Enter')]);
    expect(last(seen[1]?.asked ?? [])).not.toContain('"o"');
    expect(last(seen).asked).toHaveLength(7);
  });

  it('AS 지도는 거르는 칸에 색을 입히고, 초기화하면 모두 비운다', async () => {
    const seen = await same({ query: 'dashboard=as', replies: { [DATA]: READY } }, [
      (hand) => hand.type('as-bucket-filter', 'pending', 'change'), (hand) => hand.type('as-avail-days-filter', 'weekend', 'change'),
      (hand) => hand.type('map-search-input', '가람', 'input'), (hand) => hand.click('reset')]);
    expect(seen[1]?.html).toContain('filter-active');
    expect(last(seen).html).not.toContain('filter-active');
  });

  it('F5 와 Ctrl+R 은 지도만 다시 부른다', async () => {
    const seen = last(await same({ replies: { [DATA]: READY } }, [
      (hand) => hand.key(null, { key: 'F5' }), (hand) => hand.key(null, { key: 'r', ctrlKey: true }), (hand) => hand.key(null, { key: 'r' })]));
    expect(seen.asked.filter((line) => line.includes('map_data'))).toHaveLength(3);
  });

  it('ESC 는 상세가 열려 있으면 상세만 닫고, 아니면 지도를 닫는다', async () => {
    vi.spyOn(window, 'opener', 'get').mockReturnValue(window);
    vi.spyOn(window, 'close').mockImplementation(() => neighbours.log('창 닫기'));
    const show = (display: string): Step => () => { (document.getElementById('order-detail-panel') as HTMLElement).style.display = display; };
    const seen = last(await same({ replies: { [DATA]: READY } },
      [show('block'), (hand) => hand.key(null, { key: 'Escape' }), show('none'), (hand) => hand.key(null, { key: 'Escape' })]));
    expect(seen.happened.slice(-4)).toEqual([['상세 닫기'], ['막음', false], ['창 닫기'], ['막음', false]]);
  });

  it.each([
    ['dashboard=as&date=2026-02-03', '/erp/as?tab=incomplete'],
    ['dashboard=shipment&date=2026-02-03', '/erp/shipment?date=2026-02-03'],
    ['date=2026-02-03', '/erp/measurement?date=2026-02-03'],
    ['', '/'],
  ])('닫으면 지도를 연 화면으로 간다 (%s)', async (query, target) => {
    vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => neighbours.log('이동', url));
    vi.spyOn(window.history, 'length', 'get').mockReturnValue(1);
    const seen = last(await same({ query, replies: { [DATA]: READY } }, [(hand) => hand.click('close')]));
    expect(last(seen.happened)).toEqual(['이동', target]);
  });

  it('날짜 없이 열었고 앞 화면이 있으면 뒤로 간다', async () => {
    vi.spyOn(window.history, 'length', 'get').mockReturnValue(2);
    vi.spyOn(window.history, 'back').mockImplementation(() => neighbours.log('뒤로'));
    const seen = last(await same({ replies: { [DATA]: READY } }, [(hand) => hand.click('close')]));
    expect(last(seen.happened)).toEqual(['뒤로']);
  });
});
