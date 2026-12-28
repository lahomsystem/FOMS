/** 일정 지도 창. 가짜 카카오 지도와 가짜 서버로 옛 파일과 새 코드를 함께 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/common/foms-schedule-map.js?raw';
import { cleanFiles, compare, flush, put, win } from './files_pair';

const load = () => import('../../../frontend/frame/files/schedule-map');
const REF = { lat: 37.5, lng: 127, address: `  서울시 <홍길동> "댁" ${'가'.repeat(90)}` };
const TARGET = { lat: 37.6, lng: 127.1, address: "경기도 & '김철수' 댁", name: '김철수' };
const ROUTE = { success: true, data: { route_coords: [[37.5, 127], [37.55, 127.05]], summary: { distance_text: '12km', duration_text: '30분', toll_text: '무료' } } };
const BARE = { success: true, data: { route_coords: [[1, 2]], distance_km: 7 } };

let log: unknown[] = [];
let frames: (() => void)[] = [];
let calls: { url: string; answer: (body: unknown, status?: number) => void; fail: () => void }[] = [];

function fakeMaps(broken = false) {
  return {
    load: (done: () => void) => done(),
    LatLng: class { constructor(public lat: number, public lng: number) {} },
    LatLngBounds: class { points: unknown[] = []; extend(point: unknown) { this.points.push(point); } },
    Map: class {
      constructor(box: Element, options: unknown) { log.push(['map', box.id, options]); }
      setBounds(bounds: { points: unknown[] }, ...pad: number[]) { if (broken) throw new Error('bounds'); log.push(['bounds', bounds.points, pad]); }
      relayout() { if (broken) throw new Error('relayout'); log.push(['relayout']); }
    },
    CustomOverlay: class { constructor(o: { content: HTMLElement; position: unknown; yAnchor: number }) { log.push(['pin', o.content.outerHTML, o.position, o.yAnchor]); } },
    Polyline: class { constructor(o: Record<string, unknown>) { log.push(['line', o.path, o.strokeWeight, o.strokeColor, o.strokeOpacity]); } },
  };
}

interface Setup { sdk?: boolean; broken?: boolean; key?: string }

function prepare({ sdk = true, broken = false, key = 'js key' }: Setup = {}) {
  log = [];
  frames = [];
  calls = [];
  document.head.innerHTML = '';
  document.body.innerHTML = ['a', 'b'].map((id) => `<div id="${id}"><div id="scheduleMapContainer" data-kakao-js-key="${key}">전</div><div id="scheduleMapRouteInfo"></div></div>`).join('');
  if (sdk) win.kakao = { maps: fakeMaps(broken) };
  win.bootstrap = { Modal: { getOrCreateInstance: (modal: Element) => ({ show: () => log.push(['show', modal.id]) }) } };
  put(window, 'requestAnimationFrame', (run: () => void) => frames.push(run));
  put(console, 'warn', (...parts: unknown[]) => log.push(['warn', String(parts[0]), String(parts[1])]));
  // 불러오는 스크립트는 문서에 넣지 않고 붙들어 둔다.
  put(document.head, 'appendChild', (node: HTMLScriptElement) => { log.push(['script', node.id, node.async, node.getAttribute('src') ?? node.src]); win.lastScript = node; return node; });
  put(window, 'fetch', (url: string, ...rest: unknown[]) => new Promise((resolve, reject) => {
    log.push(['fetch', url, rest.length]);
    calls.push({ url, answer: (body, status = 200) => resolve({ status, json: async () => body }), fail: () => reject(new Error('net')) });
  }));
}

const modal = (id = 'a') => document.getElementById(id)!;
const fire = (name: string, id = 'a') => modal(id).dispatchEvent(new Event(name));
const open = (extra: object = {}, id = 'a') => win.FOMS_SCHEDULE_MAP.open({ modalEl: modal(id), ref: REF, target: TARGET, ...extra });
const seen = () => structuredClone({ log, html: document.body.innerHTML, frames: frames.length });
const frame = () => frames.splice(0).forEach((run) => run());

async function same(act: () => Promise<unknown>) {
  const [before, after] = await compare(oldText, load, act);
  expect(after).toEqual(before);
  return after;
}

afterEach(() => { cleanFiles(); delete win.lastScript; });

describe('일정 지도', () => {
  it.each([['받은 글대로', ROUTE], ['글이 없으면 숫자로', BARE]])('경로를 %s 보이고 길을 긋는다', async (_name, answer) => {
    const after = await same(async () => {
      prepare();
      open({ scoreText: '3.2km' });
      const waiting = seen();
      fire('shown.bs.modal');
      await flush();
      calls[0]!.answer(answer);
      await flush();
      frame();
      const drawn = seen();
      fire('hidden.bs.modal');
      return [waiting, drawn, seen()];
    });
    expect(JSON.stringify(after)).toContain('line');
    expect(JSON.stringify(after)).toContain('경로 정보');
  });

  it.each<[string, (call: (typeof calls)[number]) => void]>([
    ['연결이 끊기면', (call) => call.fail()],
    ['요청이 너무 많으면', (call) => call.answer(null, 429)],
    ['서버가 거절하면', (call) => call.answer({ success: false, error: '키 없음' })],
    ['답이 비었으면', (call) => call.answer(null)],
    ['길이 비었으면', (call) => call.answer({ success: true, data: { route_coords: [] } })],
  ])('%s 까닭을 보인다', async (_name, settle) => {
    for (const scoreText of ['<3km>', '']) {
      const after = await same(async () => {
        prepare();
        open({ scoreText });
        fire('shown.bs.modal');
        await flush();
        settle(calls[0]!);
        await flush();
        const first = seen();
        open();
        fire('shown.bs.modal');
        await flush();
        return [first, seen()];
      });
      expect(JSON.stringify(after)).toContain('경로 계산 실패');
    }
  });

  it('창을 연달아 열면 늦게 온 답은 버리고, 받아 둔 길은 다시 묻지 않는다', async () => {
    const after = await same(async () => {
      prepare();
      open();
      open({ target: { ...TARGET, lat: 35 } }, 'b');
      fire('shown.bs.modal');
      fire('shown.bs.modal', 'b');
      await flush();
      calls[0]!.answer(ROUTE);
      await flush();
      open();
      fire('shown.bs.modal');
      await flush();
      calls[1]!.answer(BARE);
      await flush();
      frame();
      calls[1]?.answer(BARE);
      await flush();
      open();
      fire('shown.bs.modal');
      await flush();
      frame();
      return seen();
    });
    expect(JSON.stringify(after)).toContain('경로 정보');
  });

  it('늦게 온 앞 창의 답은 뒤에 연 창을 덮지 않는다', async () => {
    await same(async () => {
      prepare();
      open();
      fire('shown.bs.modal');
      await flush();
      open({ target: { ...TARGET, lat: 35 } }, 'b');
      fire('shown.bs.modal', 'b');
      await flush();
      calls[1]!.answer(ROUTE);
      await flush();
      calls[0]!.fail();
      await flush();
      frame();
      return seen();
    });
  });

  it.each([['지도 도구가 뜨면', 'load'], ['불러오기가 막히면', 'error'], ['불러왔는데 비었으면', 'empty']])('지도 도구를 한 번만 부른다: %s', async (_name, how) => {
    const after = await same(async () => {
      prepare({ sdk: false });
      open();
      fire('shown.bs.modal');
      open({}, 'b');
      fire('shown.bs.modal', 'b');
      if (how === 'load') win.kakao = { maps: fakeMaps() };
      if (how === 'error') win.lastScript.onerror();
      else win.lastScript.onload();
      await flush();
      return [seen(), typeof win.__fomsKakaoSdkPromise.then, await win.__fomsKakaoSdkPromise];
    });
    expect(JSON.stringify(after).match(/foms-kakao-maps-sdk/g)).toHaveLength(1);
  });

  it('키가 없거나 지도가 맞추기에 실패해도 멈추지 않는다', async () => {
    for (const setup of [{ sdk: false, key: '' }, { broken: true }]) {
      await same(async () => {
        prepare(setup);
        open();
        fire('shown.bs.modal');
        await flush();
        calls[0]!.answer(ROUTE);
        await flush();
        frame();
        return [seen(), win.__fomsKakaoSdkPromise];
      });
    }
  });

  it('받을 것이 모자라면 창을 열지 않는다', async () => {
    const after = await same(async () => {
      prepare();
      win.FOMS_SCHEDULE_MAP.open();
      open({ modalEl: null });
      open({ ref: { ...REF, lat: 'x' } });
      open({ target: { ...TARGET, lng: undefined } });
      open({ modalEl: document.createElement('div') });
      delete win.bootstrap;
      open();
      return seen();
    });
    expect(JSON.stringify(after)).not.toContain('show');
  });

  it('파일이 다시 돌아도 처음 것이 계속 일한다', async () => {
    cleanFiles();
    prepare();
    await load();
    const first = win.FOMS_SCHEDULE_MAP;
    vi.resetModules();
    await load();
    expect(win.FOMS_SCHEDULE_MAP).toBe(first);
    expect(Object.keys(first)).toEqual(['open']);
  });
});
