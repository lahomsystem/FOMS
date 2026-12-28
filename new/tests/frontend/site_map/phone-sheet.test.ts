/** 휴대폰 아래 창이 옛것과 같은지 본다. 창 높이는 700, 화면 높이는 800 이라 멈추는 자리는 full 0 · half 284 · peek 636 이다. */

import { describe, expect, it, vi } from 'vitest';
import { both, heightOf, type Screen, type Step } from './support/phone-sheet';

const HEADER = '.order-list-header';
const LIST = '#order-list-content';

/** 옛것과 새것이 걸음마다 같은지 보고, 새것이 남긴 것을 준다. */
async function same(screen: Screen, steps: Step[]) {
  const { old, fresh } = await both(screen, steps);
  expect(fresh).toEqual(old);
  return { seen: fresh, last: fresh[fresh.length - 1], logs: fresh.flatMap((one) => one.log) };
}

/** 천천히 끌어 놓는다. */
const drag = (from: string, start: number, ...ys: number[]): Step[] => [
  (hand) => { hand.down(from, start); },
  ...ys.map((y): Step => (hand) => { hand.wait(1000); hand.move(y); }),
  (hand) => { hand.up(); },
];

describe('끌어서 높이 바꾸기', () => {
  it.each<[string, string, Step[], string]>([
    ['위로 끌기', 'half', drag(HEADER, 400, 300, 150), 'full'],
    ['아래로 끌기', 'half', drag(HEADER, 400, 500, 700), 'peek'],
    ['조금 끌면 제자리', 'half', drag(HEADER, 400, 420), 'half'],
    ['끝까지 올리고 더 끌기', 'full', drag(HEADER, 100, -500), 'full'],
    ['끝까지 내리고 더 끌기', 'peek', drag(HEADER, 600, 2000), 'peek'],
    ['두 높이의 한가운데면 낮은 쪽', 'full', drag(HEADER, 100, 242), 'half'],
  ])('천천히 끌면 가까운 높이에 멈춘다: %s', async (_, stored, steps, height) => {
    expect(heightOf((await same({ stored }, steps)).last)).toBe(height);
  });

  const flick = (by: number): Step[] => [
    (hand) => { hand.down(HEADER, 400); },
    (hand) => { hand.wait(20); hand.move(400 + by); },
    (hand) => { hand.up(); },
  ];
  it.each([
    ['peek', -30, 'half'], ['half', -30, 'full'], ['full', -30, 'full'],
    ['full', 30, 'half'], ['half', 30, 'peek'], ['peek', 30, 'peek'],
    ['half', -10, 'half'],
  ])('빠르게 튕기면 다음 높이로 간다: %s 에서 %i', async (stored, by, height) => {
    expect(heightOf((await same({ stored }, flick(by))).last)).toBe(height);
  });

  it('살짝 누르면 높이가 차례로 바뀌고, 끈 뒤의 클릭 한 번은 버린다', async () => {
    const tap: Step[] = [(hand) => { hand.down(HEADER, 400); hand.up(); }, (hand) => { hand.click(HEADER); }];
    const { seen } = await same({}, [...tap, ...tap, ...tap, ...drag(HEADER, 400, 390), (hand) => { hand.click(HEADER); }, (hand) => { hand.click(HEADER); }]);
    expect(seen.map(heightOf)).toEqual(['half', 'half', 'full', 'full', 'peek', 'peek', 'half', 'half', 'half', 'half', 'half', 'full']);
    // 6px 까지는 떨림으로 보고 클릭을 버리지 않는다.
    expect(heightOf((await same({}, [...drag(HEADER, 400, 406), (hand) => { hand.click(HEADER); }])).last)).toBe('full');
  });

  it('목록은 맨 위에서 아래로 끌 때만 창을 잡는다', async () => {
    expect(heightOf((await same({}, drag(LIST, 400, 405, 420, 700))).last)).toBe('peek');
    const scrolled = await same({}, [(hand) => { hand.scrollList(50); }, ...drag(LIST, 400, 420, 700)]);
    expect(heightOf(scrolled.last)).toBe('half');
    const up = await same({}, drag(LIST, 400, 380, 700));
    expect(heightOf(up.last)).toBe('half');
    expect(up.logs).not.toContain('화면 밀림 막음');
  });

  it('다른 손가락과 마우스 오른쪽 단추는 보지 않고, 끌다가 끊겨도 멈춘다', async () => {
    const { seen, last } = await same({}, [
      (hand) => { hand.down(HEADER, 400, { pointerType: 'mouse', button: 2 }); hand.move(700); hand.up(); },
      (hand) => { hand.down(HEADER, 400); },
      (hand) => { hand.down(HEADER, 100, { pointerId: 2 }); hand.move(900, { pointerId: 2 }); hand.up(900, { pointerId: 2 }); },
      (hand) => { hand.wait(1000); hand.move(700, { cancelable: false }); },
      (hand) => { hand.wait(0); hand.move(690); },
      (hand) => { hand.cancel(); },
    ]);
    expect(seen.map(heightOf)).toEqual(['half', 'half', 'half', 'half', 'half', 'half', 'peek']);
    expect(last?.body).not.toContain('fmm-dragging');
  });

  it('자판으로도 높이를 바꾼다', async () => {
    const { seen } = await same({}, ['Enter', ' ', 'Spacebar', 'a'].map((key): Step => (hand) => { hand.key(key, HEADER); }));
    expect(seen.map(heightOf)).toEqual(['half', 'full', 'peek', 'half', 'half']);
  });
});

describe('높이 되살리기', () => {
  it.each([['peek', 'peek'], ['half', 'half'], ['full', 'full'], ['이상한 값', 'half'], [undefined, 'half'], ['blocked', 'half']])('저장된 높이로 시작한다: %s', async (stored, height) => {
    const { seen, logs } = await same({ stored }, [(hand) => { hand.click(HEADER); }]);
    expect(heightOf(seen[0])).toBe(height);
    expect(logs.some((line) => line.includes(stored === 'blocked' ? '스냅 저장 불가' : '높이 저장 fomsMapSheetSnap='))).toBe(true);
  });
});

describe('주문 상세', () => {
  it('열면 화면 전체로 올리고 닫으면 제자리로 돌린다', async () => {
    const { seen, logs } = await same({}, [(hand) => { hand.open(7); }, (hand) => { hand.open(8); }, (hand) => { hand.close(); }, (hand) => { hand.open(9); }]);
    expect(seen.map((one) => one.bodyClass)).toEqual(['', 'foms-map-detail-open', 'foms-map-detail-open', '', 'foms-map-detail-open']);
    expect(seen[1]?.focused).toBe('닫기');
    expect(logs.filter((line) => /기록|뒤로/.test(line))).toEqual(['기록 넣기 {"fomsMapDetail":1}', '뒤로', '기록 넣기 {"fomsMapDetail":1}']);
  });

  it.each<[string, Step, string[]]>([
    ['뒤 가림막', (hand) => { hand.click('.fmm-detail-backdrop'); }, ['상세 닫기', '뒤로']],
    ['ESC', (hand) => { hand.key('Escape'); }, ['상세 닫기', '뒤로']],
    ['뒤로 가기', (hand) => { hand.back(); }, ['상세 닫기']],
    ['다른 글쇠', (hand) => { hand.key('a'); }, []],
  ])('여러 길로 닫는다: %s', async (_, close, log) => {
    const { last } = await same({}, [(hand) => { hand.open(7); }, close]);
    expect(last?.log).toEqual(log);
    expect(last?.bodyClass).toBe(log.length ? '' : 'foms-map-detail-open');
  });

  it('닫힌 뒤의 ESC 는 지도를 닫고 뒤로 가기는 그냥 둔다', async () => {
    const { logs } = await same({}, [(hand) => { hand.back(); }, (hand) => { hand.key('Escape'); }]);
    expect(logs.pop()).toBe('지도 닫기');
  });

  it('방문 기록을 못 바꾸는 브라우저에서도 열고 닫는다', async () => {
    const { logs } = await same({ historyBlocked: true }, [(hand) => { hand.open(7); }, (hand) => { hand.close(); }]);
    expect(logs).not.toContain('뒤로');
  });

  it.each([true, false])('지도 핀에서 열면 휴대폰일 때만 창을 끝까지 올린다 (휴대폰: %s)', async (phone) => {
    const { last } = await same({ phone }, [(hand) => { hand.openFromPin(7); }]);
    expect(heightOf(last)).toBe(phone ? 'full' : undefined);
    expect(last?.log.slice(0, 2)).toEqual(['주문 고르기 7', '상세 받기 7']);
  });
});

describe('화면 너비', () => {
  it('넓은 화면에서는 아무것도 하지 않는다', async () => {
    const { seen } = await same({ phone: false }, [
      ...drag(HEADER, 400, 700), (hand) => { hand.click(HEADER); }, (hand) => { hand.key('Enter', HEADER); },
      (hand) => { hand.open(7); }, (hand) => { hand.key('Escape'); }, (hand) => { hand.down('#map-content', 10); hand.upOn('#map-content', 10); },
    ]);
    expect(seen.every((one) => !one.body.includes('fmm-'))).toBe(true);
  });

  it('너비가 바뀌면 켜고 끄며, 열린 상세도 따라간다', async () => {
    const { seen } = await same({ phone: false, detailShown: true, stored: 'full' }, [true, true, false, true].map((phone): Step => (hand) => { hand.resize(phone); }));
    expect(seen.map(heightOf)).toEqual([undefined, 'full', 'full', undefined, 'full']);
    expect(seen.map((one) => one.bodyClass !== '')).toEqual([false, true, true, false, true]);
  });

  it('상세를 연 채 넓어지면 뒤로 가기가 상세를 닫지 않는다', async () => {
    const { logs } = await same({}, [(hand) => { hand.open(7); }, (hand) => { hand.resize(false); }, (hand) => { hand.back(); }, (hand) => { hand.close(); }]);
    expect(logs).not.toContain('뒤로');
  });

  it.each(['.order-list-header', '#order-list-content', '.map-right-panel', '.map-left'])('조각이 없는 화면에서도 상세는 열리고 닫힌다: %s', async (without) => {
    if (without === '.map-right-panel') return void await same({ without }, []);
    await same({ without }, [(hand) => { hand.open(7); }, (hand) => { hand.close(); }, (hand) => { hand.openFromPin(8); }]);
  });
});

describe('지도 누르기', () => {
  it.each<[string, Step, string]>([
    ['빈 자리', (hand) => { hand.down('#map-content', 10); hand.wait(400); hand.upOn('#map-content', 20); }, 'peek'],
    ['오래 누름', (hand) => { hand.down('#map-content', 10); hand.wait(401); hand.upOn('#map-content', 10); }, 'half'],
    ['위아래로 밂', (hand) => { hand.down('#map-content', 10); hand.upOn('#map-content', 21); }, 'half'],
    ['옆으로 밂', (hand) => { hand.down('#map-content', 10); hand.upOn('#map-content', 10, { clientX: 111 }); }, 'half'],
    ['단추', (hand) => { hand.down('#map-button', 10); hand.upOn('#map-button', 10); }, 'half'],
    ['핀의 창', (hand) => { hand.down('#popup-text', 10); hand.upOn('#popup-text', 10); }, 'half'],
    ['다른 데서 시작함', (hand) => { hand.upOn('#map-content', 10); }, 'half'],
  ])('빈 자리를 짧게 누를 때만 창을 내린다: %s', async (_, tap, height) => {
    expect(heightOf((await same({}, [tap, tap])).last)).toBe(height);
  });
});

it('떠나면 문서와 창에 단 것을 거둔다', async () => {
  vi.resetModules();
  document.body.innerHTML = '<div class="map-right-panel"><div class="order-list-header"></div><div id="order-list-content"></div><div id="order-detail-panel" style="display: block;"></div></div>';
  const media = Object.assign(new EventTarget(), { matches: true });
  vi.stubGlobal('matchMedia', () => media);
  const { startPhoneSheet } = await import('../../../frontend/site_map/phone-sheet/sheet');
  const close = vi.fn();
  const leaving = new AbortController();
  startPhoneSheet({ loadOrderDetail: async () => undefined, closeOrderDetail: close, selectOrder: () => undefined }, leaving.signal);
  expect(document.body.className).toBe('foms-map-detail-open');
  leaving.abort();
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  window.dispatchEvent(new Event('popstate'));
  media.matches = false;
  media.dispatchEvent(new Event('change'));
  expect(close).not.toHaveBeenCalled();
  expect(document.body.className).toBe('foms-map-detail-open');
  document.body.className = '';
  vi.unstubAllGlobals();
});
