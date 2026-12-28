/** 펜 끝이 닿았는지, 손날을 가리는지, 진단 띠와 획 요약이 옛 `pen-touch` 와 같은지 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import type { Log } from './browser';
import { type Scene, type Seen, type Step, plain, same, together, wait } from './home-screen';
import { blockStorage, dice } from './pen-old';
import { send } from './touch-scene';

type Touch = typeof import('../../../frontend/production_floor/pen/touch');
interface Gates { down: (event: Event) => string; move: (event: Event, active: object | null) => string; refuse: (event?: Event) => boolean }
const PATH = '/erp/production/home?tab=parts';
const DEBUG = { url: `${PATH}&pendebug=1` };
const KEY = 'foms_pen_maxp';

let notes: Log = [];
let fresh: Touch | null = null;
let active: { id: number } | null = null;
let writing = true;
const gates = (): Gates => Reflect.get(window, 'FomsPenTouch') as Gates;
/** 묶음 안에서 부르는 것은 새 모듈에서, 옛것은 창에서 찾는다. */
const inside = (): Pick<Touch, 'rub' | 'drain' | 'LOG'> => fresh ?? Reflect.get(window, 'FomsPenTouch') as Touch;
const doors = (): Pick<Gates, 'down' | 'move'> => (fresh ?? gates()) as Gates;

const start = async (): Promise<void> => {
  fresh = await import('../../../frontend/production_floor/pen/touch');
  fresh.startTouch();
};
function before(log: Log): void {
  notes = log;
  fresh = null;
  active = null;
  writing = true;
  need(document, '[data-foms-prod-home]').insertAdjacentHTML('beforeend', '<div data-pp-viewer data-test-viewer><i data-stage></i></div><b data-outside></b>');
  vi.stubGlobal('FomsPen', { editing: () => writing, inking: () => active !== null });
}
const look = (steps: Step[], more: Partial<Scene> = {}): Promise<Seen> => (
  same({ page: 'mine-cutter', scripts: ['pen-touch'], swap: { 'pen-touch': start }, before, steps, ...more }));

/** 펜 사건 하나를 쏘고, 쓰는 판이 하듯 문에 묻는다. */
const pointer = (type: string, more: object = {}): Step => () => {
  const event = send(need(document, '[data-stage]'), `pointer${type}`, {
    pointerId: 7, pointerType: 'pen', button: 0, buttons: 1, pressure: 0.5, width: 3.4, height: 2.6, clientX: 100, clientY: 50, timeStamp: Date.now(), ...more }, notes);
  if (type === 'down') {
    const answer = doors().down(event);
    if (answer === 'ok') active = { id: (event as PointerEvent).pointerId };
    notes.push(['down', answer, inside().rub(event as PointerEvent)]);
  } else if (type === 'move') {
    const answer = doors().move(event, active);
    if (answer === 'end') active = null;
    if (answer === 'start' && doors().down(event) === 'ok') active = { id: (event as PointerEvent).pointerId };
    notes.push(['move', answer, inside().rub(event as PointerEvent)]);
  } else if (active?.id === (event as PointerEvent).pointerId) active = null;
};
const down = (more?: object): Step => pointer('down', more);
const move = (more?: object): Step => pointer('move', more);
const up = (more?: object): Step => pointer('up', { buttons: 0, pressure: 0, ...more });

/** 손 사건을 쏘고, 확대하는 쪽이 하듯 받을지 묻는다. 손은 [번호, 반지름] 으로 적는다. */
type Finger = [id: number, radius: number];
const touch = (type: string, all: Finger[], changed: Finger[] = all): Step => () => {
  const list = (fingers: Finger[]): object[] => fingers.map(([identifier, radius]) => ({ identifier, radiusX: radius, radiusY: radius / 2 }));
  const event = send(need(document, '[data-stage]'), `touch${type}`, { touches: list(all), changedTouches: list(changed) }, notes);
  notes.push(['refuse', gates().refuse(event)]);
};
const edit = (yes: boolean): Step => () => { writing = yes; };
const drain: Step = () => { notes.push(['drain', inside().LOG, plain(inside().drain())]); };
const answers = (seen: Seen, name: string): unknown[] => seen.log.filter(([kind]) => kind === name).map(([, answer]) => answer);
const strokes = (seen: Seen): Record<string, unknown>[] => seen.log.filter(([kind]) => kind === 'drain').flatMap(([, , body]) => (body as { strokes: Record<string, unknown>[] }).strokes);
const strip = (): string => document.querySelector('[data-pp-pendbg]')?.textContent ?? '';

describe('펜 끝이 닿았는지', () => {
  it('떠 있는 펜은 쓰지 않고, 떨어지면 끝내고, 다시 닿으면 새 선을 연다', async () => {
    const seen = await look([
      down(), move({ pressure: 0.04 }), move({ pressure: 0.03 }), move({ pressure: 0.04 }), move({ pressure: 0.06 }), up(),
      down({ pressure: 0.02 }), up(), move(), down({ buttons: 0 }), move({ buttons: 2 })]);
    expect(answers(seen, 'down')).toEqual(['ok', 'no', 'no']);
    expect(answers(seen, 'move')).toEqual(['ok', 'end', 'ok', 'start', 'ok', 'ok']);
  });

  it('필압을 주지 않는 펜은 단추만 본다', async () => {
    const seen = await look([down({ pressure: 0 }), move({ pressure: 0 }), up()]);
    expect(answers(seen, 'down')).toEqual(['ok']);
  });

  it('필압 폭이 좁은 펜은 문턱을 낮추고, 본 가장 센 필압을 남긴다', async () => {
    const seen = await look([down({ pressure: 0.06 }), up(), down({ pressure: 0.02 }), up(), down({ pressure: 0.01 }), () => { notes.push(['남은 것', localStorage.getItem(KEY)]); }]);
    expect(answers(seen, 'down')).toEqual(['ok', 'ok', 'no']);
    expect(answers(seen, '남은 것')).toEqual(['0.06']);
  });

  it.each(['0.9', '0', '2', '글'])('남아 있던 필압이 %s 일 때도 같다', async (saved) => {
    const seen = await look([down({ pressure: 0 }), down({ pressure: 0.04 })], { local: { [KEY]: saved } });
    expect(answers(seen, 'down')[0]).toBe(saved === '0.9' ? 'no' : 'ok');
  });

  it('저장소가 막혀 있어도 쓴다', async () => {
    const seen = await look([down(), up()], { before: (log) => {
      before(log);
      blockStorage();
    } });
    expect(answers(seen, 'down')).toEqual(['ok']);
  });

  it('마우스는 왼쪽 단추만, 손가락은 받지 않고, 펜 지우개는 알아본다', async () => {
    const mouse = { pointerType: 'mouse', pointerId: 1 };
    const seen = await look([
      down(mouse), move(mouse), up(mouse), down({ ...mouse, buttons: 2 }), down({ pointerType: 'touch' }), move({ pointerType: 'touch' }),
      down({ buttons: 32, button: 5 }), move({ buttons: 32, button: -1 }), move({ pointerId: 9 }), up({ button: 5 })]);
    expect(answers(seen, 'down')).toEqual(['ok', 'no', 'no', 'ok']);
    expect(seen.log.filter(([kind, , rubbed]) => (kind === 'down' || kind === 'move') && rubbed)).toHaveLength(2);
  });

  it('앱 쪽에서 문을 감싸면 그 문에 묻는다', async () => {
    const seen = await look([() => { gates().down = () => 'no'; gates().move = () => 'end'; }, () => {
      // 옛것은 창에서 찾은 문을, 새것은 묶음 안의 이름을 부른다.
      notes.push(['감싼 문', doors().down(new Event('pointerdown')), doors().move(new Event('pointermove'), null)]);
    }]);
    expect(seen.log).toContainEqual(['감싼 문', 'no', 'end']);
  });
});

describe('손날', () => {
  it('펜을 쓰는 중이거나 가까이 있으면 손을 다 뗄 때까지 받지 않는다', async () => {
    const seen = await look([
      down(), touch('start', [[1, 10]]), up(), wait(700), touch('move', [[1, 10]]), touch('end', [], [[1, 10]]), touch('start', [[2, 10]]), touch('end', [], [[2, 10]]),
      move({ buttons: 0 }), wait(599), touch('start', [[3, 10]]), touch('cancel', [], [[3, 10]]), wait(1), touch('start', [[4, 10]])]);
    expect(answers(seen, 'refuse')).toEqual([true, true, true, false, false, true, true, false]);
  });

  it('넓게 닿으면 받지 않되, 두 손가락이면 크기를 보지 않는다', async () => {
    const seen = await look([
      touch('start', [[1, 41]]), touch('move', [[1, 10]]), touch('start', [[1, 50], [2, 50]], [[2, 50]]), touch('end', [[1, 50]], [[2, 50]]), touch('end', [], [[1, 9]]),
      touch('start', [[1, 40]]), touch('start', [])]);
    expect(answers(seen, 'refuse')).toEqual([true, true, false, true, true, false, false]);
  });

  it('보기 화면의 손과 손이 아닌 사건은 그대로 받는다', async () => {
    const seen = await look([touch('start', [[1, 60]]), edit(false), touch('move', [[1, 60]]), down(), touch('start', [[1, 60]]), () => {
      notes.push(['refuse', gates().refuse()], ['refuse', gates().refuse(new Event('pointerdown'))]);
    }]);
    expect(answers(seen, 'refuse')).toEqual([true, false, false, false, false]);
  });

  it('쓰는 화면에서만 길게 누르기 메뉴를 막는다', async () => {
    const menu = (target: () => EventTarget): Step => () => { send(target(), 'contextmenu', {}, notes); };
    const stage = (): Element => need(document, '[data-stage]');
    const seen = await look([menu(stage), menu(() => need(document, '[data-outside]')), menu(() => document), edit(false), menu(stage)]);
    expect(answers(seen, 'contextmenu')).toEqual([true, false, false, false]);
  });
});

describe('획 요약', () => {
  it('획마다 끝난 까닭과 앞 획과의 틈을 적는다', async () => {
    const seen = await look([
      move({ buttons: 1, pressure: 0.02 }), down(), move({ clientX: 103, clientY: 54, pressure: 0.7 }), wait(20), move({ clientX: 110 }), up({ clientX: 110 }), wait(300),
      down({ clientX: 140 }), pointer('cancel'), down({ pressure: 0.02 }), move(), down({ pointerId: 8 }), move({ pointerId: 8, pressure: 0.01 }), drain, drain], DEBUG);
    expect(strokes(seen).map(({ st, end }) => [st, end])).toEqual([['down', 'up'], ['down', 'cancel'], ['late', 'again'], ['down', 'lift']]);
    expect(strokes(seen)[0]).toMatchObject({ n: 3, hv: 1, plo: 500, phi: 700, gap: -1 });
  });

  it('40개까지 두고 20개씩 꺼낸다', async () => {
    const seen = await look([...Array.from({ length: 43 }, (_, nth) => [down({ clientX: nth }), up({ clientX: nth })]).flat(), drain, drain, drain], DEBUG);
    expect(strokes(seen)).toHaveLength(40);
  });

  it.each([['2026-12-09T23:59:59+09:00', false], ['2026-12-10T00:00:00+09:00', true], ['2026-12-23T23:59:59+09:00', true], ['2026-12-24T00:00:00+09:00', false]])(
    '%s 에는 주소에 없을 때 모으는지가 %s 다', async (now, on) => {
      const seen = await look([down(), up(), drain], { url: PATH, before: (log) => { before(log); vi.setSystemTime(new Date(now)); } });
      expect(answers(seen, 'drain')).toEqual([on]);
      expect(strokes(seen)).toHaveLength(on ? 1 : 0);
      expect(document.querySelector('[data-pp-pendbg]')).toBeNull();
    });
});

describe('진단 띠', () => {
  it('쓰는 화면에서만 보이고, 같은 꼴이 잇따르면 한 줄로 센다', async () => {
    const texts: string[] = [];
    const read: Step = () => { texts.push(strip()); };
    await look([
      down(), up(), move({ buttons: 0, pressure: 0 }), move({ buttons: 0, pressure: 0, clientX: 3 }), down({ pressure: 0.02 }), move(), pointer('cancel'), read,
      touch('start', [[1, 60]]), touch('move', [[1, 60]]), down({ pointerType: 'mouse' }), down({ buttons: 32 }), read, up(), touch('end', [], []),
      edit(false), wait(400), move()], DEBUG);
    const [first = '', second = ''] = texts.slice(2);
    for (const word of ['pointermove pen', '×2', '안 닿음 — 안 씀', '다시 닿음 — 새 선']) expect(first).toContain(word);
    for (const word of ['버림 손바닥(넓음)', '지우개', '끊김 1', '필압 최대 0.50']) expect(second).toContain(word);
    expect(need(document, '[data-pp-pendbg]').hidden).toBe(true);
  });

  it('쓸 때 늦어진 시간과 펜으로 찍은 수를 함께 적는다', async () => {
    const stats = (log: Log): void => {
      before(log);
      vi.stubGlobal('FomsPenStat', { line: () => { throw new Error('고장'); } });
      vi.stubGlobal('FomsPenTapStat', { line: () => '펜 찍기 3' });
    };
    await look([down()], { ...DEBUG, before: stats });
    expect(strip()).toContain('\n펜 찍기 3\n');
  });

  it('새 화면의 펜 찍기가 센 수를 읽는다', async () => {
    const startTap = async (): Promise<void> => { (await import('../../../frontend/production_floor/common/stylus-tap')).startStylusTap(); };
    await look([down(), wait(400)], { ...DEBUG, scripts: ['stylus-tap', 'pen-touch'], swap: { 'stylus-tap': startTap, 'pen-touch': start } });
    expect(strip()).toMatch(/\n펜 찍기 \d+ · 됨 /);
  });

  it('쓰는 중에 펜을 놓친 것만 센다', async () => {
    const lost: Step = () => { send(need(document, '[data-stage]'), 'lostpointercapture', { pointerId: 7, pointerType: 'pen', buttons: 0, pressure: 0, width: 1, height: 1 }, notes); };
    await look([lost, down(), lost], DEBUG);
    expect(strip()).toContain('잡기 풀림 1');
  });
});

it.each([1, 2, 3, 4, 5, 6])('아무 차례로나 닿고 떼도 같다 (%i)', async (seed) => {
  const roll = dice(seed * 7919);
  const pick = <T>(...all: T[]): T => all[roll(all.length)] as T;
  const anything = (): Step => {
    const finger: Finger = [1 + roll(2), pick(8, 39, 41, 60)];
    const pen = pointer(pick('down', 'move', 'move', 'move', 'move', 'up', 'cancel'), {
      pointerId: pick(7, 7, 7, 7, 8), pointerType: pick('pen', 'pen', 'pen', 'pen', 'mouse', 'touch'), button: pick(0, -1, 5), buttons: pick(0, 1, 1, 1, 1, 2, 32, 33),
      pressure: pick(0, 0.02, 0.036, 0.05, 0.3, 0.8), clientX: roll(500), clientY: roll(500) });
    const hand = touch(pick('start', 'move', 'end', 'cancel'), pick<Finger[]>([], [finger], [[1, 20], finger]), [finger]);
    const pause: Step = ((ms: number) => () => { vi.advanceTimersByTime(ms); })(pick(5, 100, 650));
    return pick(pen, pen, pen, pen, hand, hand, pause, edit(pick(true, true, true, false)));
  };
  const steps = Array.from({ length: 12 }, () => together(...Array.from({ length: 40 }, anything), drain));
  const seen = await look(steps, DEBUG);
  expect(new Set(answers(seen, 'move')).size).toBe(3);
  expect(new Set(answers(seen, 'refuse')).size).toBe(2);
  expect(strokes(seen).length).toBeGreaterThan(5);
});
