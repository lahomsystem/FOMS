/** 핀 그리기와 접고 펴기가 옛 지도와 같은지 본다. 옛것과 새것에 같은 주문을 주고 같은 일을 시킨다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { MapOrder } from '../../../frontend/site_map/kakao/state';
import { need } from '../support/screen';
import { fakeKakao } from './support/kakao';
import type { FakeKakao } from './support/kakao';
import { freshMap, mapBox, runOldMap } from './support/old-map';
import type { SiteMap } from './support/old-map';

interface Stage {
  map: SiteMap;
  kakao: FakeKakao;
  box: HTMLElement;
  /** 지도 칸의 크기를 바꾸고 알린다. */
  resize(width: number, height: number): void;
}
type Step = (stage: Stage) => unknown;
interface Setup {
  level?: number;
  /** 핀 하나의 크기. 0 이면 아직 잴 수 없는 때다. */
  pill?: [number, number];
  /** 지도 도구를 이 시험에 맞게 바꾼다. */
  tools?: (kakao: FakeKakao) => void;
  key?: string;
}
interface Seen { pins: string[]; calls: unknown[][]; logs: string[]; answer: unknown; active: boolean; watching: boolean }

const order = (id: number, more: Partial<MapOrder> = {}): MapOrder => ({
  id, latitude: 37 + id, longitude: 127 + id, address: `시험로 ${id}`, customer_name: `손님 ${id}`, status: 'MEASURE', ...more,
});
/** 같은 주소의 주문 여러 건. */
const stack = (count: number, address = '같은 곳', from = 1): MapOrder[] =>
  Array.from({ length: count }, (_, i) => order(from + i, { address, latitude: 37, longitude: 127 }));
/** 주소는 다르지만 멀리 보면 한 칸에 드는 주문. */
const near = (id: number, more: Partial<MapOrder> = {}): MapOrder => order(id, { latitude: 0.01, longitude: 0.001 * id, ...more });

const draw = (orders: MapOrder[]): Step => ({ map, box }) => map.render(box, structuredClone(orders));
const redraw = (orders: MapOrder[]): Step => ({ map, box }) => { map.updateMarkers(box, structuredClone(orders)); };
const zoom = (level: number): Step => ({ kakao }) => { kakao.level = level; kakao.fire('zoom_changed'); };
const look = (...view: FakeKakao['view']): Step => ({ kakao }) => { kakao.view = view; };
const fire = (kind: string): Step => ({ kakao }) => { kakao.fire(kind); };
const tap = (selector: string): Step => () => { need(document, selector).click(); };
const wait = (ms: number): Step => () => { vi.advanceTimersByTime(ms); };
const resize = (width: number, height: number): Step => (stage) => { stage.resize(width, height); };

/** 지도 칸의 크기를 재는 도구를 흉내 낸다. */
function sizes(): { resize: Stage['resize']; watching(): boolean } {
  let told = (): void => undefined;
  let watching = false;
  const size = { width: 0, height: 0 };
  vi.stubGlobal('ResizeObserver', class {
    constructor(act: () => void) { told = act; }
    observe(): void { watching = true; }
    disconnect(): void { watching = false; }
  });
  vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockImplementation(() => size.width);
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(() => size.height);
  return { watching: () => watching, resize: (width, height) => { Object.assign(size, { width, height }); told(); } };
}

/** 한쪽을 처음부터 끝까지 돌리고, 걸음마다 핀과 지도에 시킨 일을 적는다. */
async function play(load: () => SiteMap | Promise<SiteMap>, setup: Setup, steps: Step[]): Promise<Seen[]> {
  vi.clearAllTimers();
  const kakao = fakeKakao(setup.level);
  setup.tools?.(kakao);
  vi.stubGlobal('kakao', { maps: kakao.maps });
  const [width, height] = setup.pill ?? [0, 0];
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue({ width, height } as DOMRect);
  const logs: string[] = [];
  const log = (...what: unknown[]): void => { logs.push(what.map(String).join(' ')); };
  vi.spyOn(console, 'warn').mockImplementation(log);
  vi.spyOn(console, 'debug').mockImplementation(log);
  const box = mapBox(setup.key);
  const size = sizes();
  const stage: Stage = { map: await load(), kakao, box, resize: size.resize };
  const seen: Seen[] = [];
  for (const step of steps) {
    const answer = await step(stage);
    seen.push(structuredClone({
      pins: Array.from(document.querySelectorAll('.foms-kmap-canvas > *'), (node) => node.outerHTML),
      calls: kakao.calls, logs, answer, active: stage.map.isActive(), watching: size.watching(),
    }));
  }
  vi.restoreAllMocks();
  return seen;
}

/** 두 쪽이 걸음마다 같은지 보고, 새것의 마지막 모습을 돌려준다. */
async function sameAsOld(setup: Setup, steps: Step[]): Promise<Seen> {
  const old = await play(runOldMap, setup, steps);
  const now = await play(async () => (await freshMap()).map, setup, steps);
  expect(now).toEqual(old);
  return now[now.length - 1] as Seen;
}

beforeEach(() => { vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('핀의 모양', () => {
  it.each<[string, Partial<MapOrder>, string]>([
    ['보통 주문', {}, '손님 1'],
    ['글자로만 넣는 이름', { customer_name: `<b>&"'` }, '&lt;b&gt;&amp;'],
    ['여덟 글자를 넘는 이름', { customer_name: '가나다라마바사아자' }, '가나다라마바사아…'],
    ['빈 주문', { customer_name: null, status: null }, '정보없음'],
    ['출고 번호', { pin_prefix: '<12>', pin_name: '가나다라마바사아자' }, '&lt;12&gt; 가나다라마바사아…'],
    ['출고 번호만', { pin_prefix: '3', pin_name: null }, '3 정보없음'],
    ['담당자 색', { manager_name: '가', manager_bg_color: '#123456', manager_text_color: '#ffffff' }, '손님 1'],
    ['주말 되는 AS', { as_bucket: 'pending', as_visit_date: '2030-01-02', as_availability: { days: 'weekend' } }, '주말 가능'],
    ['평일만 되는 AS', { as_bucket: 'pending', as_visit_date: '2030-01-02', as_availability: { days: 'weekday' } }, '손님 1'],
    ['방문일 없는 AS', { as_bucket: '', as_visit_date: null, as_availability: null }, '방문일 미정'],
  ])('핀이 같다: %s', async (_, more, text) => {
    const seen = await sameAsOld({}, [draw([order(1, more)])]);
    expect(seen.pins).toHaveLength(1);
    expect(seen.pins.join()).toContain(text);
  });
});

describe('같은 자리의 핀', () => {
  it.each([[2, 0, 0], [3, 100, 40], [4, 300, 20], [5, 100, 40], [8, 50, 90]])('%i건을 펼친 자리가 같다 (핀 크기 %i×%i)', async (count, width, height) => {
    const seen = await sameAsOld({ level: 5, pill: [width, height] }, [draw([...stack(count), order(90)])]);
    expect(seen.pins).toHaveLength(count + 1);
    expect(seen.pins.join()).toContain('translate(');
  });

  it('줌에 따라 접고 편다', async () => {
    const orders = [...stack(3), ...stack(2, '다른 곳', 10).map((made) => ({ ...made, latitude: 38 })), order(90)];
    const folded = await sameAsOld({ level: 8 }, [draw(orders)]);
    expect(folded.pins).toHaveLength(3);
    const opened = await sameAsOld({ level: 8 }, [draw(orders), zoom(6), zoom(5), zoom(7), zoom(3)]);
    expect(opened.pins).toHaveLength(6);
  });
});

describe('화면에서 겹친 핀', () => {
  it('번호가 큰 주문으로 묶고, 가까이 보면 푼다', async () => {
    const orders = [near(3), near(11), near(5), order(1)];
    const joined = await sameAsOld({ level: 8 }, [draw(orders)]);
    expect(joined.pins).toHaveLength(2);
    expect(joined.pins.join()).toContain('주변 3건');
    const freed = await sameAsOld({ level: 8 }, [draw(orders), zoom(7), zoom(4)]);
    expect(freed.pins).toHaveLength(4);
    expect(freed.pins.join()).not.toContain('data-cluster-badge');
  });

  it('접힌 자리까지 세어 묶고, 건수는 하나만 보인다', async () => {
    const orders = [near(1, { address: '같은 곳' }), near(2, { address: '같은 곳' }), near(9)];
    const reversed = [near(8, { address: '같은 곳' }), near(9, { address: '같은 곳' }), near(2)];
    expect((await sameAsOld({ level: 8 }, [draw(orders)])).pins.join()).toContain('주변 3건');
    const seen = await sameAsOld({ level: 8 }, [draw(reversed), zoom(9), zoom(5), zoom(8)]);
    expect(seen.pins.join()).toContain('display: none');
  });

  it('묶은 핀을 누르면 주변 주문을, 접은 핀을 누르면 같은 자리 주문을 연다', async () => {
    const open = tap('.foms-kmap-pill');
    const joined = await sameAsOld({ level: 8 }, [draw([near(1), near(2)]), open, zoom(4), open]);
    expect(joined.pins.join()).toContain('foms-kmap-popup');
    const folded = await sameAsOld({ level: 8 }, [draw(stack(3)), open, redraw(stack(2)), open, zoom(4), open]);
    expect(folded.pins.join()).toContain('foms-kmap-popup');
  });

  it.each<[string, () => unknown]>([
    ['자리를 재는 도구가 없음', () => null],
    ['도구에 자리 재기가 없음', () => ({})],
    ['도구를 받다가 실패', () => { throw new Error('시험'); }],
    ['자리를 재다가 실패', () => ({ containerPointFromCoords: () => { throw new Error('시험'); } })],
  ])('묶을 수 없으면 핀을 그대로 둔다: %s', async (_, getProjection) => {
    const tools = ({ maps }: FakeKakao): void => { maps.Map.prototype.getProjection = getProjection as never; };
    const seen = await sameAsOld({ level: 8, tools }, [draw([near(1), near(2)])]);
    expect(seen.pins).toHaveLength(2);
  });

  it('줌을 알 수 없으면 펼쳐 둔다', async () => {
    const tools = ({ maps }: FakeKakao): void => { maps.Map.prototype.getLevel = undefined as never; };
    const seen = await sameAsOld({ tools }, [draw([...stack(2), near(5), near(6)])]);
    expect(seen.pins).toHaveLength(4);
  });
});

describe('핀이 모두 화면 밖일 때', () => {
  const orders = [order(1), order(5), order(3)];
  const away = look(0, 0, 1, 1);

  it('움직임이 멎으면 가장 가까운 핀으로 민다', async () => {
    const seen = await sameAsOld({}, [draw(orders), fire('idle'), away, fire('idle')]);
    expect(seen.calls.filter(([name]) => name === 'panTo')).toEqual([['panTo', '38,128']]);
    const partly = await sameAsOld({}, [draw(orders), look(41, 131, 43, 133), fire('idle')]);
    expect(partly.calls.some(([name]) => name === 'panTo')).toBe(false);
  });

  it('범위가 거듭 바뀌면 마지막 것만 잠시 뒤에 본다', async () => {
    const early = await sameAsOld({}, [draw(orders), away, fire('bounds_changed'), wait(200), fire('bounds_changed'), wait(249)]);
    expect(early.calls.some(([name]) => name === 'panTo')).toBe(false);
    const late = await sameAsOld({}, [draw(orders), away, fire('bounds_changed'), wait(200), fire('bounds_changed'), wait(250)]);
    expect(late.calls.filter(([name]) => name === 'panTo')).toHaveLength(1);
  });

  it('접혀 숨은 핀은 세지 않고, 핀이 없으면 가만히 있다', async () => {
    const folded = await sameAsOld({ level: 8 }, [draw(stack(3)), away, fire('idle')]);
    expect(folded.logs.join()).toContain('mapped=1 ');
    expect((await sameAsOld({}, [draw([]), away, fire('idle')])).logs).toEqual(['[kmap] idle fired']);
  });

  it.each<[string, () => unknown, string]>([
    ['이름이 contains 인 판', () => ({ contains: () => false }), 'panTo=true'],
    ['안에 있는지 묻는 도구가 없음', () => ({}), 'API 미탐지'],
    ['범위를 받다가 실패', () => { throw new Error('시험'); }, '팬 보정 실패'],
  ])('도구가 달라도 같다: %s', async (_, getBounds, text) => {
    const tools = ({ maps }: FakeKakao): void => { maps.Map.prototype.getBounds = getBounds as never; };
    expect((await sameAsOld({ tools }, [draw(orders), fire('idle')])).logs.join()).toContain(text);
  });
});

describe('다시 그리기', () => {
  it('핀만 바꾸고 보던 자리는 그대로 둔다', async () => {
    const seen = await sameAsOld({}, [redraw([order(9)]), draw([order(1), order(2)]), redraw([order(2), order(3)]), redraw([]), redraw([order(4)])]);
    expect(seen.pins).toHaveLength(1);
    expect(seen.calls.filter(([name]) => name === 'setBounds')).toHaveLength(1);
    expect(seen.calls.filter(([name]) => name === 'addControl')).toHaveLength(1);
  });

  it('찾는 조건이 바뀌면 떠 있는 지도에 다시 그리고 범위를 맞춘다', async () => {
    const seen = await sameAsOld({}, [draw([]), draw([order(1)]), draw([order(2), order(3)])]);
    expect(seen.calls.filter(([name]) => name === 'setBounds')).toHaveLength(2);
    expect(seen.calls.filter(([name]) => name === 'addControl')).toHaveLength(1);
  });

  it('지도 칸이 비워졌으면 새로 띄운다', async () => {
    const seen = await sameAsOld({}, [draw([order(1)]), ({ box }) => { box.textContent = '불러오는 중'; }, resize(10, 10), draw([order(2)])]);
    expect(seen.calls.filter(([name]) => name === 'addControl')).toHaveLength(2);
    expect(seen.watching).toBe(true);
  });

  it('고른 출발은 남기고, 그 주문이 사라지면 푼다', async () => {
    const start: Step[] = [draw([order(1), order(2)]), tap('.foms-kmap-pill'), tap('.foms-kmap-popup__route')];
    const kept = await sameAsOld({}, [...start, redraw([order(1), order(3)])]);
    expect(kept.pins.join()).toContain('--route');
    const gone = await sameAsOld({}, [...start, redraw([order(2), order(3)])]);
    expect(gone.pins.join()).not.toContain('--route');
  });
});

describe('지도 칸의 크기', () => {
  it('처음 보일 때는 맞추기만 하고, 바뀌면 핀 범위까지 맞춘다', async () => {
    const steps = [draw([order(1)]), resize(0, 0), resize(300, 200), resize(300, 200)];
    const first = await sameAsOld({}, steps);
    const later = await sameAsOld({}, [...steps, resize(200, 300), resize(0, 300)]);
    expect(later.calls.slice(first.calls.length).map(([name]) => name)).toEqual(['relayout', 'setBounds']);
    const empty = await sameAsOld({}, [draw([]), resize(300, 200), resize(200, 300)]);
    expect(empty.calls.some(([name]) => name === 'setBounds')).toBe(false);
  });

  it('지도 칸이 없어지면 그만 잰다', async () => {
    expect((await sameAsOld({}, [draw([order(1)]), ({ box }) => { box.textContent = ''; }, resize(5, 5)])).watching).toBe(false);
  });

  it('맞추다 실패해도 핀 범위는 맞춘다', async () => {
    const tools = ({ maps }: FakeKakao): void => { maps.Map.prototype.relayout = () => { throw new Error('시험'); }; };
    const seen = await sameAsOld({ tools }, [draw([order(1)]), resize(5, 5), resize(6, 6)]);
    expect(seen.calls.filter(([name]) => name === 'setBounds')).toHaveLength(1);
  });
});

describe('지도를 쓸 수 있는지', () => {
  const breakPins: Step = ({ kakao }) => { kakao.maps.CustomOverlay = class { constructor() { throw new Error('시험'); } } as never; };

  it('처음 그리다 실패하면 false 를, 떴던 뒤에는 true 를 준다', async () => {
    const first = await sameAsOld({}, [breakPins, draw([order(1)])]);
    expect([first.answer, first.active]).toEqual([false, false]);
    const later = await sameAsOld({}, [draw([order(1)]), breakPins, draw([order(2)])]);
    expect([later.answer, later.active]).toEqual([true, true]);
    const polled = await sameAsOld({}, [draw([order(1)]), breakPins, redraw([order(2)])]);
    expect(polled.logs.join()).toContain('마커 갱신 실패');
  });

  it('열쇠가 없거나 도구를 못 받으면 쓰지 않는다', async () => {
    const usable: Step = ({ map, box }) => [map.isUsable(box), map.isUsable(null)];
    expect((await sameAsOld({}, [usable])).answer).toEqual([true, false]);
    expect((await sameAsOld({ key: '' }, [usable])).answer).toEqual([false, false]);
    const without: Step = () => { vi.stubGlobal('kakao', undefined); };
    const failed = await sameAsOld({ key: '' }, [without, draw([order(1)]), ({ box }) => { box.setAttribute('data-kakao-js-key', '새 열쇠'); }, usable]);
    expect(failed.answer).toEqual([false, false]);
  });

  it('먼저 받아 두면 도구를 한 번만 받는다', async () => {
    let asked = 0;
    const scripts: Step = () => asked;
    const clean: Step = () => {
      asked = 0;
      vi.stubGlobal('kakao', undefined);
      vi.spyOn(document.head, 'appendChild').mockImplementation((node) => { asked += 1; return node; });
    };
    const warm = (key: string): Step => ({ map }) => { map.warm(key); };
    expect((await sameAsOld({}, [clean, warm(''), scripts])).answer).toBe(0);
    expect((await sameAsOld({}, [clean, warm('열쇠'), warm('열쇠'), scripts])).answer).toBe(1);
  });
});
