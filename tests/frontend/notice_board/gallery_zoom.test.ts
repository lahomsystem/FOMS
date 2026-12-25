/** 사진 창의 손짓. 옛 파일과 새 파일에 같은 손짓을 넣고 배율 · 자리 · 부른 일이 같은지 본다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { attach, startGalleryZoom } from '../../../frontend/notice_board/gallery_zoom';
import type { GalleryPhoto, Zoomer } from '../../../frontend/notice_board/gallery_zoom';
import oldText from '../../../static/js/foms/foms-notice-gallery-zoom.js?raw';

type Attach = (photo: GalleryPhoto) => Zoomer;
type Place = 'img' | 'stage';
type Finger = readonly [x: number, y: number];
type Page = Window & { fomsUiZoom?: () => number; FomsNoticeGalleryZoom?: { attach: Attach } };

const page = window as unknown as Page;

function oldAttach(): Attach {
  const holder: { FomsNoticeGalleryZoom?: { attach: Attach } } = {};
  // 옛 파일은 배율을 window 에서 읽고 마우스도 window 에서 듣는다. 내놓는 이름만 따로 받는다.
  const own = new Proxy(window, {
    get: (target, name) => {
      if (name === 'FomsNoticeGalleryZoom') return holder.FomsNoticeGalleryZoom;
      const value: unknown = Reflect.get(target, name);
      return name === 'addEventListener' ? (value as () => void).bind(target) : value;
    },
    set: (_target, name, value) => Reflect.set(holder, name, value),
  });
  new Function('window', oldText)(own);
  return holder.FomsNoticeGalleryZoom!.attach;
}

function size(node: HTMLElement, width: number, height: number): void {
  Object.defineProperty(node, 'offsetWidth', { value: width });
  Object.defineProperty(node, 'offsetHeight', { value: height });
}

/** 사진 하나를 띄운 무대. 무대는 (10, 20) 에서 시작하는 400×600 이다. */
class Stage {
  readonly stage = document.createElement('div');
  readonly img = document.createElement('img');
  readonly calls: string[] = [];
  readonly zoomer: Zoomer;

  constructor(attachTo: Attach, isBare: boolean) {
    this.stage.appendChild(this.img);
    document.body.appendChild(this.stage);
    size(this.img, 380, 500);
    this.stage.getBoundingClientRect = () => ({ left: 10, top: 20, width: 400, height: 600 }) as DOMRect;
    this.zoomer = attachTo(isBare ? { stage: this.stage, img: this.img } : {
      stage: this.stage,
      img: this.img,
      onSwipe: (step) => this.calls.push(`넘기기 ${step}`),
      onOutside: () => this.calls.push('닫기'),
    });
  }

  send(place: Place, type: string, values: object, isCancelable = true): void {
    const event = new Event(type, { bubbles: true, cancelable: isCancelable });
    for (const [name, value] of Object.entries(values)) Object.defineProperty(event, name, { value });
    this[place].dispatchEvent(event);
    if (event.defaultPrevented) this.calls.push(`${type} 막음`);
  }

  look() {
    return { transform: this.img.style.transform, classes: [...this.img.classList].sort(), calls: [...this.calls], zoomed: this.zoomer.zoomed() };
  }
}

function touches(fingers: readonly Finger[]) {
  return fingers.map(([clientX, clientY]) => ({ clientX, clientY }));
}

/** 두 무대에 같은 손짓을 넣고, 넣을 때마다 같은지 본다. */
class Pair {
  readonly old: Stage;
  readonly now: Stage;
  readonly seen: string[] = [];

  constructor(isBare = false) {
    this.old = new Stage(oldAttach(), isBare);
    this.now = new Stage(attach, isBare);
  }

  private both(act: (stage: Stage) => void): this {
    act(this.old);
    act(this.now);
    const look = this.now.look();
    expect(look).toEqual(this.old.look());
    this.seen.push(look.transform);
    return this;
  }

  touch(type: 'start' | 'move' | 'end' | 'cancel', fingers: readonly Finger[], lifted: readonly Finger[] = [], place: Place = 'img', isCancelable = true): this {
    const values = { touches: touches(fingers), changedTouches: touches(lifted) };
    return this.both((stage) => stage.send(place, `touch${type}`, values, isCancelable));
  }

  tap(at: Finger, place: Place = 'img'): this {
    return this.touch('start', [at], [], place).touch('end', [], [at], place);
  }

  mouse(type: 'mousedown' | 'click', [clientX, clientY]: Finger, place: Place = 'img', button = 0): this {
    return this.both((stage) => stage.send(place, type, { clientX, clientY, button }));
  }

  /** 마우스를 움직이고 떼는 일은 window 에서 한 번만 일어난다. */
  mouseOnWindow(type: 'mousemove' | 'mouseup', [clientX, clientY]: Finger = [0, 0]): this {
    window.dispatchEvent(Object.assign(new Event(type), { clientX, clientY }));
    return this.both(() => undefined);
  }

  wheel(deltaY: number, [clientX, clientY]: Finger): this {
    return this.both((stage) => stage.send('img', 'wheel', { clientX, clientY, deltaY }));
  }

  call(act: (zoomer: Zoomer, img: HTMLElement) => void): this {
    return this.both((stage) => act(stage.zoomer, stage.img));
  }

  get transform(): string { return this.now.img.style.transform; }
  get calls(): string[] { return this.now.calls; }
}

/** 씨앗이 같으면 늘 같은 수가 나온다. */
function dice(seed: number) {
  let state = seed;
  const roll = (): number => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 2 ** 32;
  };
  const upTo = (top: number): number => Math.floor(roll() * top);
  const finger = (): Finger => [upTo(420), upTo(640)];
  return { upTo, finger, place: (): Place => (upTo(4) ? 'img' : 'stage') };
}

beforeEach(() => { vi.useFakeTimers({ toFake: ['Date'], now: 1_000_000 }); });
afterEach(() => {
  vi.useRealTimers();
  document.body.innerHTML = '';
  delete page.fomsUiZoom;
  delete page.FomsNoticeGalleryZoom;
});

it('사진을 한 번 누르면 누른 자리에서 2배가 되고, 다시 누르면 돌아온다', () => {
  const pair = new Pair().tap([110, 220]);
  expect(pair.transform).toBe('translate(100px,100px) scale(2)');
  expect(pair.calls).toEqual(['touchend 막음']);
  expect(pair.tap([300, 300]).transform).toBe('');
});

it('사진 바깥을 누르면 닫고, 커져 있으면 확대만 푼다', () => {
  const pair = new Pair().tap([20, 30], 'stage');
  expect(pair.calls).toContain('닫기');
  pair.calls.length = 0;
  pair.old.calls.length = 0;
  pair.tap([110, 220]).tap([20, 30], 'stage');
  expect(pair.transform).toBe('');
  expect(pair.calls).not.toContain('닫기');
});

it('오래 누르거나 11px 넘게 움직이면 누르기로 치지 않는다', () => {
  for (const [moved, waited, isTap] of [[10, 299, true], [11, 0, false], [0, 300, false]] as const) {
    const pair = new Pair().touch('start', [[100, 100]]).touch('move', [[100, 100 + moved]]);
    vi.advanceTimersByTime(waited);
    pair.touch('end', [], [[100, 100 + moved]]);
    expect(pair.transform !== '').toBe(isTap);
  }
});

it('커지지 않았을 때 옆으로 40px 넘게 밀면 앞뒤 사진으로 넘어간다', () => {
  const swipe = (dx: number, dy: number) => {
    const to: Finger = [200 + dx, 200 + dy];
    return new Pair().touch('start', [[200, 200]]).touch('move', [to]).touch('end', [], [to]).calls.filter((call) => call.startsWith('넘기기'));
  };
  expect(swipe(-40, 0)).toEqual(['넘기기 1']);
  expect(swipe(40, 39)).toEqual(['넘기기 -1']);
  expect(swipe(39, 0)).toEqual([]);
  expect(swipe(50, 50)).toEqual([]);
});

it('커진 사진은 한 손가락으로 옮기고 화면 끝에서 멈춘다', () => {
  const pair = new Pair().tap([210, 320]).touch('start', [[200, 300]]).touch('move', [[250, 340]]);
  expect(pair.transform).toBe('translate(50px,40px) scale(2)');
  expect(pair.touch('move', [[900, 900]]).transform).toBe('translate(180px,200px) scale(2)');
  pair.touch('end', [], [[900, 900]]);
  expect(pair.calls.some((call) => call.startsWith('넘기기'))).toBe(false);
});

it('두 손가락으로 4배까지 키우고, 하나를 떼면 이어서 옮긴다', () => {
  const pair = new Pair().touch('start', [[160, 300], [260, 300]]).touch('move', [[110, 280], [310, 300]]);
  expect(pair.transform).toContain('scale(2.0');
  pair.touch('move', [[0, 0], [420, 640]]);
  expect(pair.transform).toContain('scale(4)');
  pair.touch('end', [[420, 640]], [[0, 0]]).touch('move', [[380, 600]]);
  const pulled = pair.transform;
  pair.touch('end', [], [[380, 600]]);
  expect(pair.transform).toBe(pulled);
  expect(pair.calls.some((call) => call.startsWith('넘기기'))).toBe(false);
});

it('두 손가락을 1배까지 오므리거나 손짓이 끊기면 제자리로 온다', () => {
  const pinched = new Pair().touch('start', [[160, 300], [260, 300]]).touch('move', [[200, 300], [220, 310]]);
  expect(pinched.touch('end', [], [[200, 300], [220, 310]]).transform).toBe('');
  const broken = new Pair().touch('start', [[160, 300], [260, 300]]).touch('move', [[40, 200], [260, 300]]).touch('cancel', []);
  expect(broken.now.look().classes).toEqual(['is-zoomed']);
});

it('세 손가락 가운데 하나를 떼도 두 손가락이 남아 있으면 화면 끝에 맞추지 않는다', () => {
  const pair = new Pair().touch('start', [[160, 300], [260, 300]]).touch('move', [[10, 20], [210, 20]]);
  const spread = pair.transform;
  expect(pair.touch('end', [[10, 20], [210, 20]], [[300, 300]]).transform).toBe(spread);
  expect(pair.touch('end', [], [[10, 20]]).transform).not.toBe(spread);
});

it('두 손가락이 같은 자리에서 시작하면 움직여도 그대로다', () => {
  const pair = new Pair().touch('start', [[160, 300], [160, 300]]).touch('move', [[100, 300], [260, 300]]);
  expect(pair.transform).toBe('');
  expect(pair.calls).toEqual([]);
});

it('마우스로 끌면 옮기고, 뒤따르는 click 은 누르기로 치지 않는다', () => {
  const pair = new Pair().mouse('mousedown', [210, 320]).mouseOnWindow('mouseup').mouse('click', [210, 320]);
  expect(pair.transform).toBe('translate(0px,0px) scale(2)');
  pair.mouse('mousedown', [210, 320]).mouseOnWindow('mousemove', [240, 330]).mouseOnWindow('mouseup').mouse('click', [240, 330]);
  expect(pair.transform).toBe('translate(30px,10px) scale(2)');
  pair.mouse('mousedown', [210, 320]).mouseOnWindow('mousemove', [212, 322]).mouseOnWindow('mouseup').mouse('click', [212, 322]);
  expect(pair.transform).toBe('');
});

it('오른쪽 단추로는 끌지 않는다', () => {
  const pair = new Pair().mouse('click', [210, 320]).mouse('mousedown', [210, 320], 'img', 2).mouseOnWindow('mousemove', [300, 400]);
  expect(pair.transform).toBe('translate(0px,0px) scale(2)');
});

it('바퀴로 키우고 줄인다', () => {
  const pair = new Pair().wheel(-1, [110, 220]);
  expect(pair.transform).toContain('scale(1.1)');
  expect(pair.wheel(1, [110, 220]).transform).toBe('');
});

it('화면 크기 배율은 쓸 때마다 다시 읽는다', () => {
  const pair = new Pair().tap([110, 220]);
  page.fomsUiZoom = () => 1.25;
  pair.call((zoomer) => zoomer.zoomAt(2, 210, 320));
  expect(pair.transform).toBe('translate(80px,80px) scale(2)');
  page.fomsUiZoom = () => 0.8;
  pair.touch('start', [[200, 300]]).touch('move', [[390, 300]]);
  expect(pair.seen.length).toBeGreaterThan(4);
});

it('돌려준 함수로도 확대하고 풀 수 있다', () => {
  const pair = new Pair().call((zoomer, img) => zoomer.tapAt(img, 110, 220));
  expect(pair.now.zoomer.zoomed()).toBe(true);
  expect(pair.call((zoomer) => zoomer.reset()).transform).toBe('');
});

it('넘길 곳과 닫을 일을 주지 않아도 멈추지 않는다', () => {
  const pair = new Pair(true).tap([20, 30], 'stage').touch('start', [[200, 200]]).touch('move', [[100, 200]]).touch('end', [], [[100, 200]]);
  expect(pair.transform).toBe('');
});

it('아무렇게나 섞은 손짓 60벌에서도 옛것과 같다', () => {
  let changes = 0;
  for (let seed = 1; seed <= 60; seed += 1) {
    const { upTo, finger, place } = dice(seed);
    const pair = new Pair(seed % 7 === 0);
    const fingers = (least: number): Finger[] => Array.from({ length: least + upTo(3) }, finger);
    const acts = [
      () => pair.touch('start', fingers(1), [], place()),
      () => pair.touch('move', fingers(1), [], place(), upTo(3) > 0),
      () => pair.touch('move', fingers(1), [], place()),
      () => pair.touch('end', fingers(0), upTo(5) ? [finger()] : [], place(), upTo(3) > 0),
      () => pair.touch('end', [], [finger()], place()),
      () => pair.touch('cancel', []),
      () => pair.tap(finger(), place()),
      () => pair.mouse('mousedown', finger(), place(), upTo(4) ? 0 : 2),
      () => pair.mouseOnWindow('mousemove', finger()),
      () => pair.mouseOnWindow('mouseup'),
      () => pair.mouse('click', finger(), place()),
      () => pair.wheel(upTo(3) ? -100 : 100, finger()),
      () => { vi.advanceTimersByTime(upTo(400)); },
      () => { const zoom = [1, 0.8, 1.25][upTo(3)]!; page.fomsUiZoom = () => zoom; },
    ];
    for (let step = 0; step < 80; step += 1) acts[upTo(acts.length)]!();
    changes += new Set(pair.seen).size;
    delete page.fomsUiZoom;
    document.body.innerHTML = '';
  }
  expect(changes).toBeGreaterThan(600);
});

it('옛 화면이 먼저 실은 손짓이 있으면 바꾸지 않는다', () => {
  const first = { attach };
  page.FomsNoticeGalleryZoom = first;
  startGalleryZoom();
  expect(page.FomsNoticeGalleryZoom).toBe(first);
  delete page.FomsNoticeGalleryZoom;
  startGalleryZoom();
  expect(page.FomsNoticeGalleryZoom).toEqual({ attach });
});
