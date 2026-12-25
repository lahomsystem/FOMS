/** 크게 보기의 확대 · 이동을 옛 `parts-zoom` 과 견준다. 칸은 800 × 600, 그림은 그 안에 600 × 500 으로 놓인 것으로 친다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import type { Log } from './browser';
import { type Scene, type Step, changed, click, fire, same, wait } from './home-screen';

const VIEWER = () => import('../../../frontend/production_floor/board/viewer').then((module) => module.startViewer());
const ZOOM = () => import('../../../frontend/production_floor/board/zoom').then((module) => module.startZoom());

type Point = [x: number, y: number];

const stage = (): HTMLElement => need(document, '[data-pp-v-zoom]');
const picture = (): HTMLImageElement => need(document, '[data-pp-v-img]');
const moved = (): string => document.querySelector<HTMLElement>('[data-pp-v-img]')?.style.transform ?? '';
const scaleOf = (): number => Number(/scale\(([\d.]+)\)/.exec(moved())?.[1] ?? 1);

const box = { width: 800 };

/** 그림은 키운 만큼 크게 잰다. */
function layOut(): void {
  box.width = 800;
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function measured(this: Element) {
    if (this.matches('[data-pp-v-zoom]')) return new DOMRect(0, 40, box.width, 600);
    if (this.matches('[data-pp-v-img]')) return new DOMRect(100, 90, 600 * scaleOf(), 500 * scaleOf());
    return new DOMRect(0, 0, 0, 0);
  });
}

const zoomed = (steps: Step[], { before, ...more }: Partial<Scene> = {}) => same({
  page: 'board-lead', swap: { 'parts-zoom': ZOOM }, answers: [], ...more,
  steps: [click('[data-pp-open]'), ...steps],
  before: (log: Log) => { layOut(); before?.(log); },
});

const touches = (points: Point[]) => points.map(([clientX, clientY], identifier) => ({ clientX, clientY, identifier, target: stage() }));
const touch = (type: string, now: Point[], gone: Point[] = []): Step => fire(stage, () => (
  Object.assign(new Event(type, { bubbles: true, cancelable: true }), { touches: touches(now), changedTouches: touches(gone.length ? gone : now) })));
const start = (...points: Point[]): Step => touch('touchstart', points);
const move = (...points: Point[]): Step => touch('touchmove', points);
const lift = (gone: Point, ...left: Point[]): Step => touch('touchend', left, [gone]);
const tap = (x: number, y: number): Step => () => { start([x, y])(); lift([x, y])(); };
const mouse = (target: () => EventTarget, type: string, clientX: number, clientY: number, button = 0): Step => (
  fire(target, () => new MouseEvent(type, { bubbles: true, cancelable: true, clientX, clientY, button })));
const wheel = (deltaY: number): Step => fire(stage, () => new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaY, clientX: 300, clientY: 200 }));
const big = click('[data-pp-v-big]');
const pinchOut: Step[] = [start([300, 300], [500, 300]), move([200, 300], [600, 320])];

describe('[크게]', () => {
  it('왼쪽 위를 기준으로 키우고 다시 누르면 되돌린다', async () => {
    const seen = await zoomed([big]);
    expect(scaleOf()).toBe(2.5);
    expect(seen.shots[2]?.[1].html).toContain('원래대로');
    expect(changed(await zoomed([big, big]))).toEqual([true, true, true]);
    expect(moved()).toBe('');
  });

  it('손가락으로 키운 것도 되돌린다', async () => {
    await zoomed([...pinchOut, lift([200, 300]), big]);
    expect(moved()).toBe('');
  });

  it('단추가 없는 화면도 같다', async () => {
    await zoomed([wheel(-1)], { before: () => need(document, '[data-pp-v-big]').remove() });
    expect(scaleOf()).toBeCloseTo(1.1);
  });
});

describe('두 번 두드리기', () => {
  it('두드린 곳을 키우고 다시 두드리면 되돌린다', async () => {
    const seen = await zoomed([tap(200, 200), tap(205, 203), wait(500), tap(200, 200), tap(200, 200)]);
    expect(changed(seen)).toEqual([true, false, true, false, true, true]);
  });

  it.each<[string, Step[]]>([
    ['사이가 뜨면', [tap(200, 200), wait(400), tap(200, 200)]],
    ['자리가 멀면', [tap(200, 200), tap(260, 200)]],
    ['오래 누르면', [start([200, 200]), wait(300), lift([200, 200]), tap(200, 200)]],
    ['밀었으면', [start([200, 200]), lift([240, 200]), start([200, 200]), lift([200, 240])]],
    ['뗀 자리를 모르면', [start([200, 200]), fire(stage, () => Object.assign(new Event('touchend'), { touches: [], changedTouches: [] }))]],
  ])('%s 두드린 것으로 치지 않는다', async (_name, steps) => {
    await zoomed(steps);
    expect(moved()).toBe('');
  });
});

describe('두 손가락', () => {
  it('벌린 만큼 손가락 가운데를 기준으로 키운다', async () => {
    await zoomed([...pinchOut, move([150, 300], [650, 340]), lift([150, 300])]);
    expect(scaleOf()).toBeGreaterThan(2);
  });

  it('다섯 배까지만 키우고 한 배보다 줄이지 않는다', async () => {
    await zoomed([start([390, 300], [410, 300]), move([0, 300], [800, 300])]);
    expect(scaleOf()).toBe(5);
    await zoomed([...pinchOut, move([395, 300], [405, 300]), lift([395, 300])]);
    expect(moved()).toBe('');
  });

  it('조금 벌렸다 떼면 한 배로 돌아온다', async () => {
    const seen = await zoomed([start([300, 300], [500, 300]), move([298, 300], [502, 300]), lift([298, 300])]);
    expect(changed(seen)).toEqual([true, false, true, true]);
    expect(moved()).toBe('');
  });

  it('한 손가락만 떼면 남은 손가락으로 옮긴다', async () => {
    const seen = await zoomed([...pinchOut, lift([200, 300], [600, 320]), move([560, 300]), lift([560, 300])]);
    expect(changed(seen)[4]).toBe(true);
  });

  it('손가락이 셋이다가 둘이 남으면 그대로 벌리기다', async () => {
    await zoomed([...pinchOut, lift([10, 10], [200, 300], [600, 320]), move([180, 300], [620, 320])]);
    expect(scaleOf()).toBeGreaterThan(2);
  });

  it('두 손가락이 겹친 채 시작하면 키우지 않는다', async () => {
    await zoomed([start([300, 300], [300, 300]), move([200, 300], [600, 300])]);
    expect(moved()).toBe('');
  });
});

describe('한 손가락과 마우스', () => {
  it('키운 그림을 가장자리까지만 옮긴다', async () => {
    const seen = await zoomed([big, start([400, 300]), move([350, 280]), move([-5000, -5000]), lift([-5000, -5000])]);
    expect(changed(seen).slice(3, 5)).toEqual([true, true]);
  });

  it('누르고 있다가 키워지면 그 자리부터 옮긴다', async () => {
    await zoomed([start([400, 300]), move([390, 300]), big, move([380, 300]), move([300, 250])]);
    expect(moved()).toContain('translate');
  });

  it('키우지 않았으면 밀어도 그대로다', async () => {
    await zoomed([start([400, 300]), move([395, 300]), mouse(stage, 'mousedown', 300, 300), mouse(() => document, 'mousemove', 200, 200)]);
    expect(moved()).toBe('');
  });

  it('휠로 키우고 줄인다', async () => {
    const seen = await zoomed([wheel(-1), wheel(-1), wheel(1), wheel(1), wheel(1)]);
    expect(changed(seen).slice(0, 5)).toEqual([true, true, true, true, true]);
    expect(moved()).toBe('');
  });

  it('마우스로 끌고, 놓은 뒤에는 따라오지 않는다', async () => {
    const drag = (x: number, y: number): Step => mouse(() => document, 'mousemove', x, y);
    const seen = await zoomed([
      big, mouse(stage, 'mousedown', 300, 300), drag(250, 260), mouse(() => document, 'mouseup', 250, 260), drag(100, 100),
      mouse(stage, 'mousedown', 300, 300, 2), drag(100, 100),
    ]);
    expect(changed(seen).slice(3)).toEqual([true, false, false, false, false]);
  });
});

describe('손짓이 끊기거나 칸이 바뀔 때', () => {
  it('전화가 와서 끊겨도 키운 것은 남고, 거의 한 배면 되돌린다', async () => {
    await zoomed([...pinchOut, touch('touchcancel', []), move([300, 300])]);
    expect(scaleOf()).toBeGreaterThan(1.9);
    await zoomed([start([300, 300], [500, 300]), move([298, 300], [502, 300]), touch('touchcancel', [])]);
    expect(moved()).toBe('');
  });

  it('창 크기가 바뀌면 그림을 칸 안으로 맞춘다', async () => {
    const seen = await zoomed([big, () => { box.width = 1600; }, fire(() => window, () => new Event('resize'))]);
    expect(changed(seen)).toEqual([true, true, false, true]);
  });

  it('키우지 않았으면 창 크기가 바뀌어도 그대로다', async () => {
    expect(changed(await zoomed([fire(() => window, () => new Event('resize'))]))).toEqual([true, false]);
  });

  it.each<[string, Scene['swap']]>([
    ['확대만', { 'parts-zoom': ZOOM }],
    ['크게 보기까지', { 'parts-viewer': VIEWER, 'parts-zoom': ZOOM }],
  ])('%s 새것이어도 장을 넘기거나 닫으면 한 배로 돌아오고, 카드가 바뀌면 남는다', async (_name, swap) => {
    await zoomed([big, fire(() => document, () => new CustomEvent('foms:part-card-updated'))], { swap });
    expect(scaleOf()).toBe(2.5);
    for (const leave of [click('[data-pp-open]', 2), click('[data-pp-v-close]')]) {
      await zoomed([big, leave], { swap });
      expect(moved()).toBe('');
    }
  });
});

describe('화면 크기 배율', () => {
  it('옮긴 거리를 배율로 나눠 적는다', async () => {
    const root = document.documentElement;
    root.setAttribute('data-foms-ui-zoom', '1.25');
    try {
      await zoomed([big], { before: () => { Object.assign(window, { fomsUiZoom: () => 1.25 }); } });
    } finally {
      root.removeAttribute('data-foms-ui-zoom');
    }
    // 왼쪽 위로 450 · 375 만큼 옮길 자리에서 가장자리에 막혀 350 · 325 가 된다.
    expect(moved()).toBe('translate(280px, 260px) scale(2.5)');
  });
});

describe('손짓을 받지 않을 때', () => {
  const tries = [big, wheel(-1), tap(200, 200), tap(200, 200), ...pinchOut, mouse(stage, 'mousedown', 300, 300)];

  it.each<[string, () => void]>([
    ['그림 주소가 없으면', () => need(document, '[data-pp-card]').setAttribute('data-view-url', '')],
    ['펜이 닿아 있으면', () => Object.assign(window, { FomsPen: { inking: () => true, editing: () => false } })],
    ['손날이 닿아 있으면', () => Object.assign(window, { FomsPenTouch: { refuse: () => true } })],
  ])('%s 키우지 않는다', async (_name, before) => {
    await zoomed(tries, { before });
    expect(moved()).toBe('');
  });

  it('그림을 못 받았거나 창이 닫혔으면 키우지 않는다', async () => {
    await zoomed([fire(picture, () => new Event('error')), ...tries]);
    expect(moved()).toBe('');
    await zoomed([() => { picture().hidden = true; }, ...tries]);
    expect(moved()).toBe('');
    await zoomed([click('[data-pp-v-close]'), ...tries]);
    expect(moved()).toBe('');
  });

  it('손날은 손짓마다 묻는다', async () => {
    const seen = await zoomed([start([1, 1]), move([2, 2]), lift([2, 2]), touch('touchcancel', []), wheel(1)], { before: (log) => {
      Object.assign(window, { FomsPenTouch: { refuse: (event?: Event) => { log.push(['refuse', event?.type]); return false; } } });
    } });
    expect(seen.log.filter(([kind]) => kind === 'refuse').map(([, type]) => type)).toEqual(['touchstart', 'touchmove', 'touchend', 'touchcancel', undefined]);
  });
});

it('펜으로 쓴 글씨도 그림과 함께 움직인다', async () => {
  await zoomed([big], { before: () => stage().insertAdjacentHTML('beforeend', '<svg data-pp-ink></svg>') });
  expect(need<HTMLElement>(document, '[data-pp-ink]').style.transform).toBe(moved());
});

it('다른 스크립트가 묻는 배율과 자리를 알려 준다', async () => {
  let ask: Step = () => undefined;
  const before = (log: Log): void => {
    ask = () => { log.push(['at', (window as unknown as { FomsPartsZoom: { state: () => object } }).FomsPartsZoom.state()]); };
  };
  const seen = await zoomed([big, () => ask()], { before });
  expect(seen.log.filter(([kind]) => kind === 'at')).toEqual([['at', { scale: 2.5, tx: 350, ty: 325 }]]);
});

it('화면을 떠난 뒤에는 마우스도 창 크기도 보지 않는다', async () => {
  const seen = await zoomed([
    big, mouse(stage, 'mousedown', 300, 300), () => { need(document, '[data-foms-prod-home]').remove(); },
    mouse(() => document, 'mousemove', 9, 9), mouse(() => document, 'mouseup', 9, 9), fire(() => window, () => new Event('resize')),
  ]);
  expect(changed(seen).slice(3)).toEqual([true, false, false, false]);
});
