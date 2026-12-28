/** 속도 재기 · 멈춤 살피기 · 홈 화면에 추가. 옛 스크립트와 새 묶음에 같은 일을 시켜 적힌 것을 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { page, put, run, same, type Note, type Pair } from './head_old_and_new';
import oldAdd from '../../../static/js/foms/a2hs-prompt.js?raw';
import oldSpeed from '../../../static/js/foms/rum-baseline.js?raw';
import oldStuck from '../../../static/js/foms/scroll-stuck-probe.js?raw';

type Observed = (list: { getEntries: () => unknown[] }) => void;

let observers: Record<string, Observed> = {};
let clock = 0;

const fire = (target: EventTarget, type: string, more: object = {}): void => {
  target.dispatchEvent(Object.assign(new Event(type, { cancelable: true }), more));
};
const sent = (log: unknown[][], metric: string): unknown[] =>
  log.filter((line) => (line[2] as { metric?: string } | undefined)?.metric === metric).map((line) => line[2]);

function fakeSender(note: Note): void {
  put(globalThis, 'Blob', () => class { constructor(readonly parts: string[], readonly options: unknown) {} });
  put(navigator, 'sendBeacon', () => (url: string, blob: { parts: string[]; options: unknown }) => {
    note('beacon', url, JSON.parse(blob.parts[0]!), blob.options);
    return true;
  });
}

const RESOURCES = [
  { name: `${location.origin}/static/js/a.js?v=1`, duration: 900.4, startTime: 10, transferSize: 0, decodedBodySize: 5, initiatorType: 'SCRIPT' },
  { name: 'https://files.example.com/주문/123.jpg?sig=abc', duration: 1200, startTime: -3, transferSize: 9, decodedBodySize: 5, initiatorType: 'img' },
  { name: '글자가 아닌 주소', duration: 700, startTime: 2, transferSize: 1, decodedBodySize: 1, initiatorType: '' },
  { name: 'https://x.example.com/api', duration: 1, startTime: 2, transferSize: 1, decodedBodySize: 1, initiatorType: 'fetch' },
];

const speed = (loadEventEnd = 4000, state = 'complete'): Pair => ({
  old: () => run(oldSpeed),
  now: () => import('../../../frontend/frame/write/speed'),
  names: ['__FOMS_RUM_SWAP_BOUND'],
  prepare: (note) => {
    observers = {};
    clock = 1000;
    fakeSender(note);
    put(document, 'readyState', () => state);
    put(performance, 'now', () => () => clock);
    put(performance, 'getEntriesByType', () => (type: string) => (type === 'navigation'
      ? [{ loadEventEnd, duration: 0, domainLookupStart: 1, domainLookupEnd: 3, connectStart: 3, connectEnd: 9, requestStart: 9,
        responseStart: 40, responseEnd: 50, domContentLoadedEventEnd: 200000, redirectStart: 5, redirectEnd: 1 }]
      : RESOURCES));
    put(window, 'PerformanceObserver', () => class {
      constructor(private readonly seen: Observed) {}
      observe(options: { type: string }): void { note('observe', options); observers[options.type] = this.seen; }
    });
    document.body.className = 'erp-mobile-v2-layout';
  },
});

const entries = (kind: string, list: unknown[]): void => observers[kind]!({ getEntries: () => list });
const press = (wait: number): void => {
  fire(document, 'pointerdown');
  clock += wait;
  fire(document, 'foms:erp-shell-fragment-swapped');
};

describe('속도 재기', () => {
  it('첫 그림 · 느린 반응 · 화면 읽기를 옛것처럼 보낸다', async () => {
    const log = await same(speed(), () => {
      entries('largest-contentful-paint', [{ startTime: 1 }, { startTime: 1234.6 }]);
      entries('largest-contentful-paint', []);
      entries('event', [{ duration: 500 }, { interactionId: 1, duration: 56 }, { interactionId: 2, duration: 120.4 }, { interactionId: 3, duration: 80 }]);
      fire(document, 'visibilitychange');
      put(document, 'visibilityState', () => 'hidden');
      fire(document, 'visibilitychange');
      fire(window, 'pagehide');
      entries('event', [{ interactionId: 4, duration: 90 }]);
      fire(window, 'pagehide');
      entries('event', [{ interactionId: 5, duration: 70 }]);
      fire(document, 'foms:erp-shell-fragment-swapped');
      vi.runAllTimers();
    });
    expect(sent(log, 'LCP')).toHaveLength(1);
    expect(sent(log, 'INP')).toHaveLength(3);
    expect(sent(log, 'LOAD')).toMatchObject([{ value: 4000, slow: [{ p: '.jpg' }, { p: '/static/js/a.js', c: 1 }, { p: '.none', h: 'unknown' }] }]);
  });

  it('하루 몫을 다 쓰면 반응 시간은 안 보내고, 저장소가 깨졌으면 보낸다', async () => {
    const log = await same(speed(100, 'loading'), () => {
      const today = new Date();
      const date = `${today.getFullYear()}-${today.getMonth() + 1}-${today.getDate()}`;
      localStorage.setItem('foms_rum_inp_daily', JSON.stringify({ date, count: 20 }));
      entries('event', [{ interactionId: 1, duration: 100 }]);
      fire(window, 'pagehide');
      localStorage.setItem('foms_rum_inp_daily', JSON.stringify({ date, count: 19 }));
      entries('event', [{ interactionId: 2, duration: 100 }]);
      fire(window, 'pagehide');
      put(window, 'kept', () => localStorage.getItem('foms_rum_inp_daily'));
      localStorage.setItem('foms_rum_inp_daily', '{깨짐');
      entries('event', [{ interactionId: 3, duration: 100 }]);
      fire(window, 'pagehide');
      fire(window, 'load');
      vi.runAllTimers();
    });
    expect(sent(log, 'INP')).toHaveLength(2);
    expect(sent(log, 'LOAD')).toHaveLength(1);
    expect(sent(log, 'LOAD')[0]).not.toHaveProperty('nav');
  });

  it('화면 바꾸는 시간은 열에 한 번, 누른 것 하나에 한 번만 보낸다', async () => {
    const log = await same(speed(0), async ({ again }) => {
      const dice = vi.spyOn(Math, 'random').mockReturnValue(0.05);
      fire(document, 'foms:erp-shell-fragment-swapped');
      press(300.4);
      fire(document, 'foms:erp-shell-fragment-swapped');
      press(0);
      press(20001);
      fire(document, 'pointerdown');
      fire(window, 'popstate');
      clock += 50;
      fire(document, 'foms:erp-shell-fragment-swapped');
      dice.mockReturnValue(0.1);
      press(300);
      dice.mockReturnValue(0.05);
      await again();
      press(200);
    });
    expect(sent(log, 'SWAP')).toMatchObject([{ value: 300 }, { value: 200 }]);
    expect(sent(log, 'LOAD')).toHaveLength(0);
  });

  it('sendBeacon 이 없으면 fetch 로 보낸다', async () => {
    const calls: unknown[][] = [];
    await same(speed(10), () => { vi.runAllTimers(); }, () => {
      const mine: unknown[] = [];
      calls.push(mine);
      put(navigator, 'sendBeacon', () => undefined);
      put(globalThis, 'fetch', () => (url: string, options: object) => {
        mine.push([url, options]);
        return Promise.reject(new Error('끊김'));
      });
    });
    expect(calls[1]).toHaveLength(1);
    expect(calls[1]).toEqual(calls[0]);
  });
});

interface Swipe { from?: Element; dx?: number; dy?: number; fingers?: number; after?: () => void }

function swipe({ from, dx = 0, dy = -200, fingers = 1, after }: Swipe = {}): void {
  const target = from ?? document.querySelector('#finger')!;
  const touches = Array.from({ length: fingers }, () => ({ clientX: 100, clientY: 400 }));
  const start = new Event('touchstart', { bubbles: true });
  Object.defineProperty(start, 'touches', { value: touches });
  target.dispatchEvent(start);
  const end = new Event('touchend', { bubbles: true });
  Object.defineProperty(end, 'changedTouches', { value: [{ clientX: 100 + dx, clientY: 400 + dy }] });
  target.dispatchEvent(end);
  after?.();
  vi.advanceTimersByTime(400);
}

let scrolled = 0;
let tall = 2000;

const stuck = (): Pair => ({
  old: () => run(oldStuck),
  now: () => import('../../../frontend/frame/write/scroll-stuck'),
  names: [],
  prepare: (note) => {
    scrolled = 0;
    tall = 2000;
    fakeSender(note);
    sessionStorage.clear();
    put(window, 'ontouchstart', () => null);
    put(window, 'scrollY', () => scrolled);
    put(window, 'innerHeight', () => 800);
    put(document, 'scrollingElement', () => document.documentElement);
    put(document.documentElement, 'scrollHeight', () => tall);
    put(performance, 'now', () => () => 4321.6);
    document.documentElement.className = 'a<b';
    document.body.innerHTML = '<div id="box" class=" one two three "><span id="finger">글</span></div>'
      + '<div style="position: fixed"><button id="tab">탭</button></div><div role="dialog" id="drawer" aria-hidden="true"></div>';
  },
});

const scrollBox = (): HTMLElement => {
  const box = document.querySelector<HTMLElement>('#box')!;
  put(box, 'scrollHeight', () => 500);
  put(box, 'clientHeight', () => 100);
  return box;
};

describe('멈춤 살피기', () => {
  it('안 움직인 손짓만 한 화면에 한 번 보낸다', async () => {
    const log = await same(stuck(), () => {
      const box = scrollBox();
      swipe({ fingers: 2 });
      swipe({ from: document.querySelector('#tab')! });
      swipe({ dy: -30 });
      swipe({ dx: 150 });
      swipe({ dy: 200 });
      scrolled = 1200;
      swipe();
      scrolled = 0;
      tall = 820;
      swipe();
      tall = 2000;
      swipe({ after: () => { scrolled = 30; } });
      scrolled = 0;
      swipe({ after: () => { box.scrollTop = 40; } });
      box.scrollTop = 0;
      swipe({ after: () => { tall = 800; } });
      tall = 2000;
      const open = document.createElement('dialog');
      open.setAttribute('open', '');
      put(open, 'offsetWidth', () => 10);
      document.body.appendChild(open);
      swipe();
      open.remove();
      swipe();
      swipe();
    });
    expect(sent(log, 'STUCK')).toMatchObject([{ value: 4322, stuck: { under: 'span#finger', dy: -200, max: 1200, ov: [] } }]);
  });

  it('한 탭에서 세 번까지만 보낸다', async () => {
    const log = await same(stuck(), async ({ again }) => {
      sessionStorage.setItem('foms-scroll-stuck-sent', '2');
      swipe();
      await again();
      swipe();
    });
    expect(sent(log, 'STUCK')).toHaveLength(1);
  });

  it('sendBeacon 이 없으면 아무것도 듣지 않는다', async () => {
    const log = await same(stuck(), () => { swipe(); }, () => { put(navigator, 'sendBeacon', () => undefined); });
    expect(log).toEqual([]);
  });
});

const add = (state = 'complete'): Pair => ({
  old: () => run(oldAdd),
  now: () => import('../../../frontend/frame/write/add-to-home'),
  names: ['__FOMS_A2HS_BOUND', 'fomsRegisterServiceWorker'],
  prepare: (note) => {
    put(document, 'readyState', () => state);
    put(window, 'matchMedia', () => (query: string) => { note('media', query); return { matches: false }; });
    page.fomsRegisterServiceWorker = () => note('register');
    document.body.innerHTML = '<div data-erp-mobile-shell></div>';
  },
});

const offerInstall = (note: Note): void => {
  const event = Object.assign(new Event('beforeinstallprompt', { cancelable: true }), {
    prompt: () => note('prompt'),
    userChoice: { finally: (done: () => void) => { done(); } },
  });
  window.dispatchEvent(event);
  note('막음', event.defaultPrevented, document.body.innerHTML);
};
const click = (selector: string): void => document.querySelector<HTMLElement>(selector)!.click();

describe('홈 화면에 추가', () => {
  it('안내 줄에서 설치를 누르거나 나중에를 누른다', async () => {
    const log = await same(add(), ({ note }) => {
      offerInstall(note);
      click('[data-a2hs-install]');
      note(document.body.innerHTML);
      offerInstall(note);
      click('[data-a2hs-dismiss]');
      note(localStorage.getItem('foms.a2hs.dismissed'), document.body.innerHTML);
      offerInstall(note);
    });
    expect(log).toContainEqual(['register']);
    expect(log).toContainEqual(['prompt']);
    expect(log).toContainEqual(['1', '<div data-erp-mobile-shell=""></div>']);
  });

  it('폰 화면이 아니거나 앱으로 연 때에는 줄이 없고, 읽는 중이면 다 읽은 뒤에 등록한다', async () => {
    const log = await same(add('loading'), ({ note }) => {
      note('아직');
      fire(document, 'DOMContentLoaded');
      put(window, 'matchMedia', () => () => ({ matches: true }));
      offerInstall(note);
      document.body.innerHTML = '';
      offerInstall(note);
    });
    expect(log.slice(0, 2)).toEqual([['아직'], ['register']]);
    expect(document.querySelector('.foms-a2hs-bar')).toBeNull();
  });
});
