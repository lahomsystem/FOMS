import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import type { Log } from './browser';
import { play, same, type Scene, type Seen, type Step, wait } from './home-screen';
import { layOut, send } from './touch-scene';

const start = async (): Promise<void> => { (await import('../../../frontend/production_floor/common/stylus-tap')).startStylusTap(); };
interface Stat { line: () => string; counts: () => Record<string, number> | null }
const stat = (): Stat => (window as unknown as { FomsPenTapStat: Stat }).FomsPenTapStat;

/** 도면 쓰기 머리 줄, 그림 칸, 굴러가는 목록, 제 상자가 없는 재시공 카드의 링크, 고정 창. */
const SCREEN = `<header data-box="0,0,1280,52">
  <button data-name="펜" data-box="10,4,58,48"><i data-box="20,10,40,40"></i></button><button data-name="형광펜" data-box="60,4,118,48"></button>
  <button data-name="잠김" data-box="200,4,250,48" disabled></button><button data-name="쓰지 않음" data-foms-pen-tap-off data-box="300,4,350,48"></button>
  <input data-name="글 칸" data-box="400,4,500,48"><button data-name="글 칸 옆" data-box="502,4,560,48"></button></header>
  <button data-pp-v-zoom data-name="그림" data-box="0,52,1280,300"></button>
  <div data-list data-box="0,300,1280,500"><a href="#" data-name="줄" data-box="0,310,600,360"></a></div>
  <div class="fph-wi" data-box="700,310,1000,400"><a href="#" class="fph-rv__go" data-name="카드"><i data-box="700,310,1000,400"></i></a></div>
  <div data-fixed style="position: fixed" data-box="0,500,1280,720"><button data-name="요청" data-box="400,510,600,562"></button>
  <div data-inner style="overflow-y: auto" data-box="0,600,1280,700"><button data-name="창 안" data-box="400,610,600,660"></button></div></div>`;

let notes: Log = [];
function before(log: Log): void {
  notes = log;
  layOut();
  need(document, '[data-foms-prod-home]').insertAdjacentHTML('beforeend', SCREEN);
  const inner = need(document, '[data-inner]');
  Object.defineProperties(inner, { scrollHeight: { value: 900 }, clientHeight: { value: 100 } });
  document.querySelectorAll('[data-name]').forEach((node) => node.addEventListener('click', () => { log.push(['눌림', node.getAttribute('data-name')]); }));
  need(document, '[data-name="그림"]').addEventListener('pointerdown', (event) => event.preventDefault());
}

type Spot = readonly [x: number, y: number];
let from: Element = document.body;
const pointer = (type: string, [clientX, clientY]: Spot, more: object = {}): Step => () => {
  if (type === 'pointerdown') from = document.elementFromPoint(clientX, clientY) ?? document.body;
  // 누르는 사이 단추가 없어지면 뗐다는 알림은 문서에 온다.
  send(from.isConnected ? from : document.body, type, { pointerId: 7, pointerType: 'pen', isPrimary: true, button: 0, pressure: 0.5, clientX, clientY, ...more }, notes);
  notes.push(['꼴', Array.from(document.querySelectorAll('.is-pen-down'), (node) => node.getAttribute('data-name'))]);
};
const down = (spot: Spot, more?: object): Step => pointer('pointerdown', spot, more);
const move = (spot: Spot, more?: object): Step => pointer('pointermove', spot, more);
const up = (spot: Spot): Step => pointer('pointerup', spot, { pressure: 0 });
const cancel = (spot: Spot): Step => pointer('pointercancel', spot, { pressure: 0 });
const touch = (type: string, [clientX, clientY]: Spot, touchType: string | undefined = 'stylus'): Step => () => {
  send(from, type, { changedTouches: [{ clientX, clientY, touchType }] }, notes);
};
const nativeClick = (selector: string): Step => () => { need(document, selector).click(); };
const say = (type: string): Step => () => { send(from, type, {}, notes); };

const PEN: Spot = [30, 20];
const alone = (steps: Step[], extra: Partial<Scene> = {}): Scene => (
  { page: 'mine-cutter', scripts: ['stylus-tap'], swap: { 'stylus-tap': start }, before, steps: [...steps, () => { notes.push(['센 것', stat().line(), stat().counts()]); }], ...extra });
const tap = (steps: Step[], extra?: Partial<Scene>): Promise<Seen> => same(alone(steps, extra));
const pressed = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === '눌림').map(([, name]) => name);
const blocked = (seen: Seen, type: string): unknown[] => seen.log.filter(([kind]) => kind === type).map(([, stopped]) => stopped);
const DEBUG = { url: '/erp/production/home?tab=parts&pendebug=1' };
const counted = (seen: Seen): unknown => seen.log[seen.log.length - 1]?.[2];

describe('펜으로 찍기', () => {
  it('떨려도 뗀 때 바로 누르고, 뒤따라온 click 은 한 번만 막는다', async () => {
    const seen = await tap([down(PEN), move([44, 24]), up([46, 26]), nativeClick('[data-name="펜"]'), nativeClick('[data-name="펜"]')]);
    expect(pressed(seen)).toEqual(['펜', '펜']);
    expect(seen.log.filter(([kind]) => kind === '꼴').map(([, names]) => names)).toEqual([['펜'], ['펜'], []]);
  });

  it('오래 댔다 떼도 누르고 메뉴는 막지만, 너무 오래 대거나 멀리 끌거나 밖에서 떼면 누르지 않는다', async () => {
    const seen = await tap([
      down(PEN), wait(700), say('contextmenu'), up(PEN), say('contextmenu'), down(PEN), wait(1300), up(PEN), down(PEN), move([30, 48]), up(PEN),
      down([110, 20]), up([130, 20]), pointer('pointerup', PEN), down(PEN), () => { need(document, '[data-name="펜"]').remove(); }, up(PEN),
    ], DEBUG);
    expect(pressed(seen)).toEqual(['펜']);
    expect(blocked(seen, 'contextmenu')).toEqual([true, false]);
    expect(counted(seen)).toMatchObject({ tries: 5, hits: 1, long: 1, move: 1, out: 2 });
  });

  it('틈에 떨어지면 가까운 단추를 누르고, 단추 아닌 곳에 온 click 을 막는다', async () => {
    const seen = await tap([down([59.5, 20]), up([59.5, 20]), nativeClick('header'), down([150, 49]), up([150, 49]), down([130, 20]), up([130, 20])], DEBUG);
    expect(pressed(seen)).toEqual(['형광펜']);
    expect(counted(seen)).toMatchObject({ native: 1, gap: 1 });
  });

  it('잠긴 단추 · 글 칸 · 그림 칸에서는 옆 단추로 옮기지 않는다', async () => {
    const spots: Spot[] = [[248, 20], [320, 20], [499, 20], [30, 54]];
    const seen = await tap(spots.flatMap((spot) => [down(spot), up(spot)]), DEBUG);
    expect(pressed(seen)).toEqual([]);
    expect(counted(seen)).toMatchObject({ tries: 0, stage: 1 });
  });

  it('제 상자가 없는 카드 링크는 카드로 재고 누른다', async () => {
    expect(pressed(await tap([down([900, 380]), up([905, 383])]))).toEqual(['카드']);
  });

  it('손가락 · 마우스 · 펜 옆 단추 · 둘째 펜은 브라우저에 맡긴다', async () => {
    const others = [{ pointerType: 'touch' }, { pointerType: 'mouse' }, { button: 2 }, { isPrimary: false }];
    expect(pressed(await tap(others.flatMap((other) => [down(PEN, other), up(PEN)])))).toEqual([]);
  });

  it('마우스를 누르거나 자판을 치거나 시간이 지나면 다음 click 을 막지 않는다', async () => {
    const again = nativeClick('[data-name="펜"]');
    const hit = [down(PEN), up(PEN)];
    const seen = await tap([...hit, down(PEN, { pointerType: 'mouse' }), again, ...hit, say('keydown'), again, ...hit, wait(900), again, ...hit, nativeClick('[data-name="줄"]'), again, ...hit, down(PEN, { pointerType: 'touch' }), again]);
    expect(pressed(seen)).toEqual(['펜', '펜', '펜', '펜', '펜', '펜', '펜', '줄', '펜']);
  });
});

describe('손가락으로 누르기', () => {
  const asWindow: Step = () => { need(document, '[data-fixed]').setAttribute('role', 'dialog'); };
  const FINGER = { pointerType: 'touch', pressure: 1 };
  const PALM = { ...FINGER, pointerId: 9, isPrimary: false };
  const REQUEST: Spot = [500, 530];
  const finger = (spot: Spot, more: object = {}): Step => down(spot, { ...FINGER, ...more });
  const lift = (spot: Spot, more: object = {}): Step => pointer('pointerup', spot, { ...FINGER, ...more });

  it('창 안 단추는 미끄러지거나 오래 대도 뗀 때 누르고, 뒤따라온 click 은 막는다', async () => {
    const seen = await tap([asWindow, finger(REQUEST), touch('touchstart', REQUEST, 'direct'), move([520, 530], FINGER), lift([520, 530]), nativeClick('[data-name="요청"]'),
      finger(REQUEST), wait(700), lift(REQUEST), wait(900), finger([500, 630]), touch('touchstart', [500, 630], 'direct'), lift([500, 630])]);
    expect(pressed(seen)).toEqual(['요청', '요청', '창 안']);
    expect(blocked(seen, 'touchstart')).toEqual([true, false]);
  });

  it('손가락으로 창을 닫고 바로 같은 자리를 누르면 그 누름은 막지 않는다', async () => {
    const close: Step = () => { need(document, '[data-name="요청"]').addEventListener('click', () => { need(document, '[data-fixed]').remove(); }); };
    const behind: Step = () => { document.body.insertAdjacentHTML('beforeend', '<button data-name="카드 뒤" data-box="400,510,600,562"></button>');
      need(document, '[data-name="카드 뒤"]').addEventListener('click', () => { notes.push(['눌림', '카드 뒤']); }); };
    const trusted: Step = () => { const click = new MouseEvent('click', { bubbles: true, cancelable: true, detail: 1, clientX: REQUEST[0], clientY: REQUEST[1] });
      Object.defineProperty(click, 'isTrusted', { value: true }); need(document, '[data-name="카드 뒤"]').dispatchEvent(click); };
    const seen = await tap([asWindow, close, finger(REQUEST), lift(REQUEST), behind, trusted, wait(300), finger(REQUEST), lift(REQUEST), trusted, finger(REQUEST), lift(REQUEST), trusted]);
    expect(pressed(seen)).toEqual(['요청', '카드 뒤', '카드 뒤']);
  });

  it('밀거나 너무 오래 대거나 브라우저가 가져가거나 손바닥이면 누르지 않는다', async () => {
    const seen = await tap([asWindow, finger(REQUEST), move([540, 530], FINGER), lift(REQUEST), finger(REQUEST), wait(1300), lift(REQUEST),
      finger(REQUEST), pointer('pointercancel', REQUEST, FINGER), lift(REQUEST), finger(REQUEST, { width: 140 }), lift(REQUEST), finger(REQUEST), finger(REQUEST), lift([700, 530])]);
    expect(pressed(seen)).toEqual([]);
  });

  it('손바닥이 함께 닿아 있으면 창 밖 단추도 누르고, 펜이 닿아 있으면 손날로 본다', async () => {
    const seen = await tap([finger(PEN), finger([640, 200], PALM), lift([640, 200], PALM), finger(PEN, { isPrimary: true }), lift(PEN)]);
    expect(pressed(seen)).toEqual([]);
    const both = await tap([finger([640, 200], { pointerId: 9 }), finger(PEN, { isPrimary: false }), lift(PEN, { isPrimary: false })]);
    expect(pressed(both)).toEqual(['펜']);
    const held = await tap([asWindow, down(PEN), finger(REQUEST, PALM), lift(REQUEST, PALM), up(PEN)]);
    expect(pressed(held)).toEqual(['펜']);
  });
});

describe('필압으로 보는 펜', () => {
  it('눌렀다 약해지면 뗀 것으로 보고, 떠서 멀어지는 움직임은 세지 않는다', async () => {
    const seen = await tap([down(PEN, { pressure: 0.07 }), move([32, 22], { pressure: 0.06 }), move([120, 90], { pressure: 0.01 }), up([140, 100])], DEBUG);
    expect(pressed(seen)).toEqual(['펜']);
    expect(counted(seen)).toMatchObject({ early: 1, move: 0 });
  });

  it('뜬 채 온 누름은 진짜로 눌린 자리의 단추로 다시 잡는다', async () => {
    const steps = [down([90, 20], { pressure: 0.02 }), move([60, 24], { pressure: 0.02 }), move(PEN, { pressure: 0.07 }), up(PEN)];
    const nowhere = [down(PEN, { pressure: 0.02 }), move([180, 20], { pressure: 0.07 }), up([180, 20])];
    expect(pressed(await tap([...steps, ...nowhere]))).toEqual(['펜']);
  });

  it('필압이 0 으로 떨어지면 떼었다고 보고, 늘 0 인 기기는 뗐다는 알림을 기다린다', async () => {
    const seen = await tap([down(PEN), move(PEN, { pressure: 0 }), up(PEN), wait(900), down(PEN, { pressure: 0 }), move([33, 20], { pressure: 0 }), up([33, 20])], DEBUG);
    expect(pressed(seen)).toEqual(['펜', '펜']);
    expect(counted(seen)).toMatchObject({ early: 1, hits: 2 });
  });
});

describe('브라우저가 끌기로 가져갈 때', () => {
  it('굴러가지 않는 창은 닿을 때부터, 굴러가는 자리는 찍기 거리까지만 끌기를 막는다', async () => {
    const row: Spot = [300, 330];
    const seen = await tap([
      touch('touchstart', row), down([500, 530]), touch('touchstart', [500, 530]), touch('touchstart', [500, 530], 'direct'), up([500, 530]), down([500, 630]), touch('touchstart', [500, 630]), up([500, 630]),
      down(row), touch('touchstart', row), move([310, 330]), touch('touchmove', [310, 330]), touch('touchmove', [310, 330], 'direct'), move([330, 330]), touch('touchmove', [330, 330]), up([330, 330]),
    ]);
    expect(blocked(seen, 'touchstart')).toEqual([false, true, false, false, false]);
    expect(blocked(seen, 'touchmove')).toEqual([true, false, false]);
    expect(pressed(seen)).toEqual(['요청', '창 안']);
  });

  it('끌기로 끝나도 손끝을 뗀 자리로 누르고, 자리를 모르면 그만둔다', async () => {
    const empty: Step = () => { send(from, 'touchend', { changedTouches: [] }, notes); };
    const seen = await tap([down(PEN), touch('touchend', PEN), cancel([36, 22]), touch('touchmove', PEN), move([31, 20]), say('contextmenu'), touch('touchend', [36, 22]), wait(900), down(PEN), cancel(PEN), empty, up(PEN)]);
    expect(pressed(seen)).toEqual(['펜']);
  });
});

describe('뒤섞인 누르기', () => {
  /** 씨앗이 같으면 늘 같은 차례다. */
  function shuffled(seed: number): Step[] {
    let turn = seed;
    const pick = <T>(all: readonly T[]): T => { turn = (turn * 48271) % 2147483647; return all[turn % all.length] as T; };
    const spots: Spot[] = [PEN, [36, 24], [59, 20], [90, 20], [124, 20], [225, 20], [320, 20], [450, 20], [498, 50], [505, 20], [300, 330], [300, 364], [900, 350], [500, 530], [500, 630], [640, 200]];
    return Array.from({ length: 220 }, () => {
      const spot = pick(spots);
      const more = { pressure: pick([0, 0.01, 0.03, 0.04, 0.07, 0.5]), pointerType: pick(['pen', 'pen', 'pen', 'pen', 'touch', 'mouse']), pointerId: pick([7, 7, 7, 8]) };
      return pick([down(spot, more), down(spot), move(spot, more), move(spot, more), up(spot), up(spot), cancel(spot), touch('touchstart', spot), touch('touchmove', spot), touch('touchend', spot),
        say('contextmenu'), say('keydown'), nativeClick('[data-name="펜"]'), nativeClick('header'), wait(pick([10, 300, 900]))]);
    });
  }
  it.each([11, 202, 3303, 44404, 550055])('차례 %i 도 옛것과 같다', async (seed) => {
    expect(pressed(await tap(shuffled(seed), DEBUG)).length).toBeGreaterThan(5);
  }, 60000);
});

describe('진단과 화면 옮기기', () => {
  /** 묶음은 화면이 바뀔 때마다 새로 실린다. */
  const reload: Step = async () => { vi.resetModules(); await start(); };
  const reloadOld: Step = () => { new Function(readFileSync('static/js/production/foms-production-stylus-tap.js', 'utf8'))(); };
  const leave: Step = () => { need(document, '[data-foms-prod-home]').remove(); document.dispatchEvent(new CustomEvent('foms:main-content-swapped')); };
  const enter = (load: Step): Step => async () => { document.body.innerHTML = '<section data-foms-prod-home></section>'; before(notes); await load(); };
  const outside: Step = () => {
    document.body.insertAdjacentHTML('beforeend', '<button data-name="밖" data-box="0,0,50,50"></button>');
    need(document, '[data-name="밖"]').addEventListener('click', () => { notes.push(['눌림', '밖']); });
  };

  it('주소에 표시가 있을 때만 세고, 걸린 시간을 글로 보여 준다', async () => {
    const seen = await tap([down(PEN), up(PEN), wait(20)], DEBUG);
    expect(seen.log[seen.log.length - 1]?.[1]).toMatch(/^펜 찍기 1 · 됨 1\(브라우저 click 도 옴 0 · 필압 약해져 뗌 0\) · 안 됨 0\(.*반응 평균 16ms 최대 16ms$/);
    const quiet = await tap([down(PEN), up(PEN), wait(20)]);
    expect(quiet.log[quiet.log.length - 1]).toEqual(['센 것', '', null]);
  });

  it('생산을 떠난 뒤에도 같은 탭의 다른 화면에서 누르고, 다시 열면 한 번만 누르며 이어서 센다', async () => {
    const trip = (load: Step): Scene => alone(
      [down(PEN), up(PEN), wait(20), down(PEN), leave, outside, up(PEN), down(PEN), move([44, 24]), up([46, 26]), enter(load), down(PEN), up(PEN), wait(20)], DEBUG);
    const seen = await play('new', trip(reload));
    expect(pressed(seen)).toEqual(['펜', '밖', '펜']);
    expect(counted(seen)).toMatchObject({ tries: 4, hits: 3, out: 1 });
    expect(seen.log).toEqual((await play('old', trip(reloadOld))).log);
  });

  it('스위치를 끄고 본문만 갈린 탭에서도 한 번 찍으면 한 번 눌린다', async () => {
    const seen = await play('new', alone([down(PEN), up(PEN), leave, enter(reloadOld), down(PEN), up(PEN)]));
    expect(pressed(seen)).toEqual(['펜', '펜']);
  });

  it('옛 스크립트가 듣고 있는 탭에서는 새로 듣지 않는다', async () => {
    const seen = await play('old', alone([reload, down(PEN), up(PEN)], {}));
    expect(pressed(seen)).toEqual(['펜']);
  });
});
