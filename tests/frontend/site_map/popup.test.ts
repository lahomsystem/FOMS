/** 핀을 눌러 뜨는 창과 길 재기가 옛 지도와 같은지 본다. 옛것과 새것에 같은 주문을 주고 같은 차례로 누른다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { annotateDuplicates } from '../../../frontend/site_map/kakao/marker-theme';
import type { MapOrder, MapPin } from '../../../frontend/site_map/kakao/state';
import { need, press, settled } from '../support/screen';
import { cut, delayed, json, page, startServer } from '../support/server';
import type { Reply } from '../support/server';
import { fakeKakao } from './support/kakao';
import { mapBox, runOldMap } from './support/old-map';

const ROUTE = 'GET /api/calculate_route';
const PILL = '.foms-kmap-pill';
const ROUTE_BUTTON = '.foms-kmap-popup__route';
const order = (id: number, more: Partial<MapOrder> = {}): MapOrder => ({
  id, latitude: 37 + id, longitude: 127 + id, address: `시험로 ${id}`, customer_name: `<손님> & "${id}"`, status: 'MEASURE', ...more,
});
const FULL: Partial<MapOrder> = {
  phone: '000-0000', manager_name: `담당 '가'`, product: '붙박이장 <b>', received_date: '2030-01-02',
  measurement_time: '10:30', as_availability_label: '주말 <가능>',
};
const AS: Partial<MapOrder> = {
  as_bucket: 'pending', as_bucket_label: '대기 <중>', as_visit_date: '2030-03-04', as_visit_dday: 2, as_content_preview: '문짝 & 경첩',
  as_recent_log_preview: '"전화함"', as_billing_text: '무상', as_received_date: '2030-02-01', phone: '000-0000',
};
const EMPTY: Partial<MapOrder> = { address: null, customer_name: null, status: null };

interface Rect { left: number; right: number; top: number; bottom: number }
interface Scene {
  orders: MapOrder[];
  phone?: boolean;
  level?: number;
  popupAt?: Rect;
  /** 상세를 여는 법을 지도를 그리는 쪽이 정했는지. */
  ownDetail?: boolean;
  /** 멀리 볼 때 화면에서 겹쳐 묶이는 주문인지. */
  cluster?: boolean;
  route?: Reply;
}
type Steps = () => Promise<void>;
type Open = (id: number) => void;

const INSIDE: Rect = { left: 100, right: 300, top: 100, bottom: 300 };

async function openOld(scene: Scene, orders: MapOrder[], onOpen: Open): Promise<void> {
  if (!scene.ownDetail) vi.stubGlobal('selectOrder', onOpen);
  await runOldMap().render(mapBox(), orders, scene.ownDetail ? { onOpenDetail: onOpen } : {});
}

/** 멀리 볼 때 여러 건을 접어 둔 핀이면 그 안의 주문. 앞의 것이 핀에 보인다. */
function foldedIn(scene: Scene, pins: MapPin[]): MapPin[] | null {
  if (scene.cluster) return [...pins].sort((a, b) => b.id - a.id);
  return (scene.level ?? 8) > 5 && pins.every((made) => made.__dupSize > 1) ? pins : null;
}

/** 새 지도 그리기는 다른 파일의 몫이라, 핀을 놓고 누르면 창을 여는 일만 여기서 한다. */
async function openNew(scene: Scene, orders: MapOrder[], onOpen: Open): Promise<void> {
  vi.resetModules();
  const [{ state }, { kakaoMaps }, popup] = await Promise.all([
    import('../../../frontend/site_map/kakao/state'), import('../../../frontend/site_map/kakao/sdk'),
    import('../../../frontend/site_map/kakao/popup'),
  ]);
  const { Map, LatLng } = kakaoMaps();
  if (scene.ownDetail) state.onOpenDetail = onOpen;
  else state.openDetail = onOpen;
  state.mapEl = document.createElement('div');
  state.mapEl.className = 'foms-kmap-canvas';
  mapBox().append(state.mapEl);
  state.map = new Map(state.mapEl, { center: new LatLng(0, 0), level: 8 });
  annotateDuplicates(orders);
  const folded = foldedIn(scene, orders);
  for (const marker of folded?.slice(0, 1) ?? orders) {
    const pill = document.createElement('div');
    pill.className = 'foms-kmap-pill';
    pill.addEventListener('click', () => {
      const position = new LatLng(marker.latitude, marker.longitude);
      if (!folded) popup.openPopup(marker, position);
      else if (scene.cluster) popup.openGroupPopup(folded, position, { title: `주변 ${folded.length}건`, fitBounds: true });
      else popup.openGroupPopup(folded, position);
    });
    state.mapEl.append(pill);
    state.markerItems.push({ pill, marker, overlay: {} as never });
  }
}

/** 한쪽을 처음부터 끝까지 돌리고, 걸음마다 화면과 지도에 시킨 일을 적는다. */
async function play(open: typeof openOld, scene: Scene, steps: Steps[]): Promise<unknown[]> {
  const kakao = fakeKakao(scene.level);
  vi.stubGlobal('kakao', { maps: kakao.maps });
  vi.stubGlobal('matchMedia', () => ({ matches: scene.phone ?? false }));
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return (this.className === 'foms-kmap-popup' ? scene.popupAt ?? INSIDE : { left: 0, right: 1000, top: 0, bottom: 800 }) as DOMRect;
  });
  const warned = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  const server = startServer();
  if (scene.route) server.on(ROUTE, scene.route);
  const opened: number[] = [];
  await open(scene, structuredClone(scene.orders), (id) => { opened.push(id); });
  kakao.calls.length = 0;
  const seen: unknown[] = [];
  for (const step of steps) {
    await step();
    seen.push(structuredClone({
      popups: Array.from(document.querySelectorAll('.foms-kmap-popup'), (node) => node.outerHTML),
      panels: Array.from(document.querySelectorAll('.foms-kmap-routecalc'), (node) => node.outerHTML),
      picked: Array.from(document.querySelectorAll(PILL), (node) => Array.from(node.classList).filter((name) => name.includes('--route'))),
      calls: kakao.calls, requests: server.requests, opened, warned: warned.mock.calls.map(([text]) => String(text)),
    }));
  }
  vi.restoreAllMocks();
  return seen;
}

/** 두 쪽이 걸음마다 같은지 보고, 새것의 마지막 모습을 돌려준다. */
async function sameAsOld(scene: Scene, steps: Steps[]): Promise<{ popups: string[]; panels: string[]; calls: unknown[][]; opened: number[]; warned: string[] }> {
  const old = await play(openOld, scene, steps);
  const now = await play(openNew, scene, steps);
  expect(now).toEqual(old);
  return now[now.length - 1] as Awaited<ReturnType<typeof sameAsOld>>;
}

const pin = (nth = 0): Steps => async () => {
  (document.querySelectorAll<HTMLElement>(PILL)[nth] as HTMLElement).click();
  await settled();
};
const click = (selector: string): Steps => () => press(document, selector);

beforeEach(() => {
  vi.stubGlobal('ResizeObserver', undefined);
  Reflect.deleteProperty(window, 'FomsMapMobileSheet');
});
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe.each([['PC', false], ['휴대폰', true]])('주문 하나의 창 (%s)', (_, phone) => {
  const VISITS: Partial<MapOrder>[] = [
    { as_visit_date: null }, { as_visit_dday: null }, { as_visit_dday: -3 }, { as_visit_dday: 0 }, { as_visit_dday: 3 }, { as_visit_dday: 4 },
  ];
  it.each<[string, Partial<MapOrder>]>([
    ['다 적힌 주문', FULL], ['거의 빈 주문', EMPTY], ['모르는 상태', { status: 'whatever' }], ['다 적힌 AS', AS],
    ['거의 빈 AS', { ...EMPTY, as_bucket: '' }], ...VISITS.map((visit): [string, Partial<MapOrder>] => [`방문일 ${JSON.stringify(visit)}`, { ...AS, ...visit }]),
  ])('창의 내용이 같다: %s', async (_name, more) => {
    const seen = await sameAsOld({ orders: [order(1, more)], phone }, [pin()]);
    expect(seen.popups).toHaveLength(1);
  });

  it('같은 주소에 두 건이면 가까이 볼 때 건수를 적는다', async () => {
    const orders = [order(1, { address: '같은 곳' }), order(2, { address: '같은 곳', ...AS })];
    const seen = await sameAsOld({ orders, phone, level: 3 }, [pin(0), pin(1)]);
    expect(seen.popups.join()).toContain('같은 주소');
  });

  it.each([true, false])('상세 보기와 닫기가 같다 (여는 법을 따로 정함: %s)', async (ownDetail) => {
    const seen = await sameAsOld({ orders: [order(7)], phone, ownDetail }, [
      pin(), click('.foms-kmap-popup__detail'), pin(), click('.foms-kmap-popup__close'),
    ]);
    expect(seen.opened).toEqual([7]);
    expect(seen.popups).toEqual([]);
  });
});

it.each<[string, Rect, unknown[] | null]>([
  ['안에 있음', INSIDE, null],
  ['왼쪽 위로 나감', { left: -20, right: 180, top: 3, bottom: 200 }, ['panBy', -28, -5]],
  ['오른쪽 아래로 나감', { left: 850, right: 1050, top: 700, bottom: 900 }, ['panBy', 58, 108]],
  ['지도보다 큼', { left: -10, right: 1100, top: 100, bottom: 200 }, ['panBy', -18, 0]],
])('창이 잘린 만큼만 지도를 민다: %s', async (_, popupAt, pan) => {
  const orders = [order(1)];
  const seen = await sameAsOld({ orders, popupAt }, [pin()]);
  expect(seen.calls.find(([name]) => name === 'panBy') ?? null).toEqual(pan);
  const onPhone = await sameAsOld({ orders, popupAt, phone: true }, [pin()]);
  expect(onPhone.calls.some(([name]) => name === 'panBy')).toBe(false);
});

it('창 안에서 굴리고 끄는 일이 지도로 새지 않는다', async () => {
  const leaked: string[] = [];
  const kinds = ['wheel', 'mousedown', 'touchstart', 'dblclick', 'mouseup'];
  await sameAsOld({ orders: [order(1)] }, [pin(), async () => {
    for (const kind of kinds) {
      need(document, '.foms-kmap-canvas').addEventListener(kind, () => { leaked.push(kind); });
      need(document, '.foms-kmap-popup__head').dispatchEvent(new Event(kind, { bubbles: true }));
    }
  }]);
  expect(leaked).toEqual(['mouseup', 'mouseup']);
});

describe.each([['PC', false], ['휴대폰', true]])('여러 건의 창 (%s)', (_, phone) => {
  const together = [
    order(1, { address: '같은 곳', measurement_time: '9시 <반>' }), order(2, { address: '같은 곳', ...EMPTY, duplicate_group_key: null }),
    order(3, { address: '같은 곳', ...AS }), order(4, { address: '같은 곳', ...AS, as_visit_date: null }), order(5, { address: '같은 곳', ...AS, as_visit_date: '곧' }),
  ].map((made) => ({ ...made, address: '같은 <곳>', latitude: 37, longitude: 127 }));

  it('같은 자리의 주문을 늘어놓고 상세 · 펼치기가 같다', async () => {
    const seen = await sameAsOld({ orders: together, phone }, [
      pin(), click('[data-order-id="3"]'), pin(), click('.foms-kmap-popup__close'), pin(), click('.foms-kmap-popup__expand'),
    ]);
    expect(seen.opened).toEqual([3]);
    expect(seen.calls).toContainEqual(['setLevel', 5, '37,127']);
    expect(seen.calls).toContainEqual(['panTo', '37,127']);
  });

  it('주소가 다른 묶음은 모두 보이게 펼친다', async () => {
    const orders = [order(1, { latitude: 0.001, longitude: 0.001 }), order(2, { latitude: 0.002, longitude: 0.05 })];
    const seen = await sameAsOld({ orders, phone, cluster: true }, [pin(), click('.foms-kmap-popup__expand')]);
    expect(seen.calls).toContainEqual(['setBounds', '0.001,0.001 ~ 0.002,0.05', 60, 60, 60, 60]);
  });

  it('주소는 달라도 자리가 같은 묶음은 그 자리를 키운다', async () => {
    const orders = [1, 2].map((id) => order(id, { latitude: 0.01, longitude: 0.01 }));
    const seen = await sameAsOld({ orders, phone, cluster: true }, [pin(), click('.foms-kmap-popup__expand')]);
    expect(seen.calls).toContainEqual(['setLevel', 5, '0.01,0.01']);
  });

  it('여러 건의 창에서도 첫 주문으로 길을 잰다', async () => {
    const seen = await sameAsOld({ orders: together, phone }, [pin(), click(ROUTE_BUTTON), pin()]);
    expect(seen.panels.join()).toContain('도착 지정');
    expect(seen.popups.join()).toContain('출발 해제');
  });
});

describe('길 재기', () => {
  const orders = [order(1), order(2, { customer_name: null }), order(3)];
  const pick = (nth: number): Steps[] => [pin(nth), click(ROUTE_BUTTON)];
  const coords = [[38, 128], [38.5, 128.5], [39, 129]];
  const answered = (data: unknown): Reply => () => json({ success: true, data });

  it.each<[string, Reply, string]>([
    ['실제 길', answered({ route_coords: coords, summary: { distance_text: '1 <km>', duration_text: '2분', toll_text: '없음' } }), '1 &lt;km&gt;'],
    ['요약이 없음', answered({ route_coords: coords, distance_km: 0, duration_min: 12, toll: 900 }), '900원'],
    ['길이 없어 직선', answered({ route_coords: [[38, 128]], summary: null }), '직선(점선)'],
    ['빈 자료', answered({}), '-km'],
    ['까닭을 적은 거절', () => json({ success: false, error: '좌표 <오류>' }, 400), '오류: 좌표 &lt;오류&gt;'],
    ['까닭 없는 거절', () => json({ success: false }, 500), '경로를 계산할 수 없습니다.'],
    ['성공인데 자료가 없음', () => json({ success: true }), '경로를 계산할 수 없습니다.'],
    ['빈 답', () => json(null), '경로를 계산할 수 없습니다.'],
    ['JSON 이 아닌 답', () => page(502), '경로 계산에 실패했습니다.'],
    ['끊김', () => cut, '경로 계산에 실패했습니다.'],
    ['알 수 없는 좌표', answered({ route_coords: [null, null] }), '경로 계산에 실패했습니다.'],
  ])('답에 따라 선 · 결과 · 요청이 같다: %s', async (_, route, text) => {
    const seen = await sameAsOld({ orders, route }, [...pick(0), ...pick(1), click('.foms-kmap-routecalc__reset')]);
    expect(seen.panels).toEqual([]);
    const shown = await sameAsOld({ orders, route }, [...pick(0), ...pick(1)]);
    expect(shown.panels.join()).toContain(text);
  });

  it('기다리는 동안 보이는 글이 같다', async () => {
    const seen = await sameAsOld({ orders, route: () => delayed().reply }, [...pick(0), ...pick(1)]);
    expect(seen.panels.join()).toContain('경로 계산 중');
  });

  it('출발을 다시 누르면 풀리고, 결과 뒤에 누르면 새 출발이 된다', async () => {
    const route = answered({ route_coords: coords });
    const freed = await sameAsOld({ orders, route }, [...pick(0), ...pick(0), pin(1)]);
    expect(freed.panels).toEqual([]);
    const again = await sameAsOld({ orders, route }, [...pick(0), ...pick(1), ...pick(2)]);
    expect(again.calls).toContainEqual(['line.setMap', false]);
  });
});
