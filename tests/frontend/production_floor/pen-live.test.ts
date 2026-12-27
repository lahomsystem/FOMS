/** 쓰는 동안 캔버스에 덧그리는 것(`pen/live.ts`)과 진단 한 줄을 옛 `foms-production-pen-live.js` 와 견준다. */
import { expect, it, vi } from 'vitest';
import { type Step, at, choose, down, frame, move, pen, same, stroke, up } from './pen-scene';

const calls = (log: unknown[], name: string): unknown[] => log.filter((entry) => Array.isArray(entry) && entry[1] === name);
const statOf = (shot: { marks: unknown[] } | undefined): string => String(shot?.marks[8]);

/** 앞으로 갈 자리를 함께 알려 주는 펜. */
const guess = (x: number, y: number, ...next: [number, number, number][]): Step => (desk) =>
  move(x, y, { getPredictedEvents: () => next.map(([nextX, nextY, after]) => at(nextX, nextY, after)) })(desk);

it('새 조각만 덧그리고 떼면 SVG 를 붙인다', async () => {
  const seen = await same({ objects: [{ type: 'pen', points: [1, 1, 9, 9], stroke: '#000000', strokeWidth: 2 }], steps: stroke([200, 200], [220, 210], [220.1, 210], [240, 260], [300, 250]) });
  expect(calls(seen.log, 'quadraticCurveTo')).toHaveLength(2);
  expect(seen.shots[1]?.stage).toContain('opacity: 1');
  expect(seen.shots[5]?.stage.match(/<g /g)).toHaveLength(1);
  expect(seen.shots[6]?.stage.match(/<g /g)).toHaveLength(2);
});

it('형광펜은 비쳐 보이고 화살표는 통째로 다시 그린다', async () => {
  const seen = await same({ steps: [choose('tool', 'marker'), ...stroke([200, 200], [260, 200]), choose('tool', 'arrow'), ...stroke([200, 200], [260, 240], [300, 300])] });
  expect(seen.shots[2]?.stage).toContain('opacity: 0.4');
  expect(calls(seen.log, 'fill')).toHaveLength(3);
});

it('예측 점은 다음 획부터 긋고 다음 사건에 지운다', async () => {
  const seen = await same({ steps: [
    down(200, 200), guess(210, 210, [220, 220, 8]), up(), down(300, 300), guess(310, 310, [320, 320, 8], [330, 330, 16], [900, 900, 40]), guess(310, 310), guess(340, 300, [350, 290, 50]),
    guess(360, 300, [5000, -900, 5]), up(), choose('tool', 'arrow'), ...stroke([300, 300], [400, 400]),
  ] });
  expect(calls(seen.log, 'drawImage')).toHaveLength(3);
  expect(calls(seen.log, 'lineTo').some((entry) => (entry as number[])[2] === 330 * 1.5)).toBe(true);
  expect(statOf(seen.shots[2])).toContain('예측 점 됨');
});

it('길어서 끊긴 선도 이어 그린다', async () => {
  const joined = Array.from({ length: 1100 }, (_, index) => ({ clientX: 110 + (index % 2) * 50, clientY: 60 + index / 4, timeStamp: 1000 }));
  const seen = await same({ steps: [down(200, 200), move(1, 1, { getCoalescedEvents: () => joined }), move(300, 300), move(320, 320), up()] });
  expect(seen.shots[5]?.objects).toHaveLength(2);
  expect(seen.shots[5]?.stage.match(/<g /g)).toHaveLength(2);
});

it('걸린 시간과 늦은 프레임을 한 줄로 알린다', async () => {
  const joined = [{ clientX: 230, clientY: 230, timeStamp: 1001 }, { clientX: 240, clientY: 240, timeStamp: 1003 }];
  const seen = await same({ steps: [
    down(200, 200), frame(16), frame(16), frame(60), move(220, 220), move(240, 240, { getCoalescedEvents: () => joined }), move(250, 250, { timeStamp: 0 }), move(400, 400, { pointerId: 7 }),
    frame(40), up(), frame(16), down(300, 300), move(310, 310),
  ] });
  expect(statOf(seen.shots[0])).toContain('아직 안 씀');
  expect(statOf(seen.shots[10])).toMatch(/긴 프레임 2 · 닿는 순간 [1-9]/);
  expect(statOf(seen.shots[10])).toContain('사건 28/초');
});

it('지우개일 때는 캔버스가 눌리지 않게 비켜 준다', async () => {
  const button = { button: 5, buttons: 32 };
  const seen = await same({ steps: [choose('tool', 'erase'), down(200, 200), up(), choose('tool', 'pen'), down(200, 200), pen('cancel', 0, 0), move(210, 210, button), down(200, 200, button), up()] });
  const aside = seen.shots.map(({ stage }) => stage.includes('pointer-events: none;'));
  expect(aside).toEqual([false, false, true, false, false, false, false, true, true, false]);
});

it('캔버스는 늘 맨 위에 있고, 치우면 함께 사라져 더 듣지 않는다', async () => {
  const seen = await same({ steps: [
    ({ ink, stage }) => { stage.appendChild(document.createElement('i')); ink.native().paint(); },
    down(200, 200), ({ ink }) => ink.destroy(), frame(100), move(210, 210), up(), ({ ink }) => ink.destroy(),
  ] });
  expect(seen.shots[1]?.stage).toMatch(/<i><\/i><canvas/);
  expect(seen.shots[3]?.stage).not.toContain('canvas');
});

it('앞에 그린 것이 달라졌으면 모두 다시 그린다', async () => {
  const seen = await same({ steps: [down(200, 200), ({ stage }) => stage.querySelector('svg')?.appendChild(document.createElement('i')), up()] });
  expect(seen.shots[3]?.stage).not.toContain('<i>');
});

it('캔버스에 그리지 못하는 기기에서도 쓴 것은 남는다', async () => {
  const { play } = await import('./pen-scene');
  const seen = await play('new', { noPaper: true, steps: stroke([200, 200], [250, 250]) });
  expect(seen.shots[3]?.objects).toHaveLength(1);
  expect(seen.shots[3]?.stage).toContain('<g ');
});

it('예측 점과 raw 사건이 있는 기기인지 알린다', async () => {
  const device = (pointer: unknown, raw: boolean) => () => {
    vi.stubGlobal('PointerEvent', pointer);
    vi.stubGlobal('onpointerrawupdate', null);
    if (!raw) Reflect.deleteProperty(window, 'onpointerrawupdate');
  };
  class WithGuess extends Event { getPredictedEvents(): unknown[] { return []; } }
  const waiting = await same({ steps: [], before: device(WithGuess, true) });
  expect(statOf(waiting.shots[0])).toContain('안 옴 · rawupdate 있음');
  const without = await same({ steps: [], before: device(class extends Event {}, false) });
  expect(statOf(without.shots[0])).toContain('없음 · rawupdate 없음');
});
