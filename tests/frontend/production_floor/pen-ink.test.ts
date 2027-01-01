/** 도면에 쓰는 판(`pen/ink.ts`)을 옛 `foms-production-pen-ink.js` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import type { Ink, InkOptions, InkWatch } from '../../../frontend/production_floor/pen/types';
import { type Step, choose, down, move, pen, same, stroke, up } from './pen-scene';

const RED = '#e11d1d';
const line = (points: number[], more: object = {}) => ({ type: 'pen', points, stroke: RED, strokeWidth: 5, ...more });
const undo: Step = ({ ink }) => ink.undo();
const redo: Step = ({ ink }) => ink.redo();
const write = (words: string): Step => ({ text }) => { text.value = words; };
const commit: Step = ({ ink }) => ink.commitText();
const png: Step = async ({ ink, log }) => { const blob = await ink.toPng(); log.push(['그림', blob?.type, blob?.size]); };
const last = <T>(list: T[]): T => list[list.length - 1] as T;

const EVERY_KIND = [
  line([10, 10, 50, 60, 90, 20]), line([0, 0, 100, 0], { stroke: '#ffd400', strokeWidth: 24, opacity: 0.4 }),
  { type: 'arrow', points: [200, 200, 320, 260], stroke: '#1c62d6', strokeWidth: 3 },
  { type: 'text', x: 30, y: 400, text: '깊이 600 <확인>', fill: '#000000', fontSize: 38 },
  { type: 'rect', x: 500, y: 500, w: 80, h: 40, fill: '#ffffff' },
];

describe('받은 기록 얹기', () => {
  it('갈래마다 그리고, 그릴 수 없는 것은 뺀다', async () => {
    const broken = [null, 3, {}, line([1, 2]), { type: 'pen' }, { type: 'text', x: 'a', y: 1, text: '글' }, { type: 'text', x: 1, y: 1 }, { type: 'rect', x: 1, y: 1, w: 0, h: 5 }];
    const seen = await same({ objects: [...EVERY_KIND, ...broken], note: { base_w: '1000', base_h: 800 }, steps: [] });
    expect(seen.shots[0]?.objects).toEqual(EVERY_KIND);
    expect(seen.shots[0]?.stage).toContain('viewBox="0 0 1000 800"');
  });

  it('원본에 쓴 기록을 1,920 그림 위에 열어도 같은 자리에 얹고, 저장할 좌표도 그대로다', async () => {
    const open = (picture: [number, number]) => same({ objects: EVERY_KIND, picture, note: { base_w: 1478, base_h: 1045 }, steps: [down(200, 200), up()] });
    const [full, light] = [await open([3508, 2480]), await open([1920, 1357])];
    expect(light.shots.map((shot) => [shot.stage, shot.objects, shot.marks[4]])).toEqual(full.shots.map((shot) => [shot.stage, shot.objects, shot.marks[4]]));
    expect(last(light.shots).marks[4]).toEqual({ w: 1478, h: 1045 });
  });

  it('목록이 아니거나 크기를 모르면 빈 판을 그림 비율로 연다', async () => {
    const seen = await same({ objects: { bad: 1 }, note: { base_w: 0, base_h: 5 }, steps: [] });
    expect(last(seen.shots).marks[4]).toEqual({ w: 1478, h: 1000 });
  });

  it('그림이 뜬 뒤에 얹고, 그 전에 치우면 얹지 않는다', async () => {
    const load: Step = async ({ stage }) => {
      const img = stage.querySelector('img') as HTMLImageElement;
      img.dispatchEvent(new Event('load'));
      img.dispatchEvent(new Event('load'));
      await Promise.resolve();
    };
    const loaded = await same({ picture: [0, 0], objects: EVERY_KIND, steps: [down(200, 200), up(), load] });
    expect(loaded.log).toContainEqual(['얹음', true]);
    const gone = await same({ picture: [0, 0], steps: [({ ink }) => { ink.fit(); ink.destroy(); }, load] });
    expect(gone.log).toContainEqual(['얹음', false]);
  });
});

describe('쓰기', () => {
  it('펜으로 쓴 선을 되돌리고 다시 한다', async () => {
    const seen = await same({ steps: [...stroke([200, 200], [210, 220], [210.2, 220.1], [260, 240]), ...stroke([300, 300], [340, 320]), undo, undo, undo, redo, redo, redo, undo, ...stroke([150, 150], [160, 170])] });
    expect(seen.shots.map(({ objects }) => (objects as unknown[]).length)).toContain(2);
    expect(last(seen.shots).objects).toHaveLength(2);
    expect(last(seen.shots).marks.slice(0, 3)).toEqual([true, false, true]);
  });

  it('쓰는 동안에는 되돌리지 않고, 저장한 때로 돌아오면 바뀐 것이 없다고 본다', async () => {
    const seen = await same({ objects: EVERY_KIND, steps: [down(200, 200), undo, redo, move(250, 250), up(), undo, redo, undo] });
    expect(last(seen.shots).marks[2]).toBe(false);
  });

  it('콕 찍은 점과 판 밖으로 나간 점', async () => {
    const seen = await same({ steps: [...stroke([200, 200]), ...stroke([20, 20], [2000, 3000])] });
    expect(last(seen.shots).objects).toEqual([line([200, 300, 200.5, 300.5]), line([0, 0, 1478, 1000])]);
  });

  it('한꺼번에 온 점을 모두 넣는다', async () => {
    const joined = [{ clientX: 210, clientY: 210 }, { clientX: 220, clientY: 200 }, { clientX: 220.1, clientY: 200 }];
    const seen = await same({ steps: [down(200, 200), move(230, 230, { getCoalescedEvents: () => joined }), move(240, 230, { getCoalescedEvents: () => [] }), up()] });
    expect((last(seen.shots).objects as { points: number[] }[])[0]?.points).toHaveLength(8);
  });

  it('형광펜 · 화살표 · 화이트 붓 · 화이트 네모', async () => {
    const drag: Step[] = stroke([200, 200], [260, 240], [220, 280]);
    const seen = await same({ steps: [
      choose('tool', 'marker'), choose('color', '#22e06b'), choose('width', 30), ...drag, choose('tool', 'arrow'), ...drag, ...stroke([300, 300], [303, 303]),
      choose('tool', 'white'), ...drag, choose('wmode', 'rect'), ...drag, ...stroke([300, 300], [301, 330]), undo,
    ] });
    expect((last(seen.shots).objects as { type: string }[]).map(({ type }) => type)).toEqual(['pen', 'arrow', 'pen']);
  });

  it('한 선이 길어지면 새 선으로 잇는다', async () => {
    const joined = Array.from({ length: 1200 }, (_, index) => ({ clientX: 110 + (index % 2) * 50, clientY: 60 + index / 4 }));
    const seen = await same({ steps: [choose('tool', 'marker'), down(200, 200), move(1, 1, { getCoalescedEvents: () => joined }), move(300, 300), up(), undo] });
    const [first, second] = seen.shots[5]?.objects as { points: number[]; opacity: number }[];
    expect(first?.points).toHaveLength(2000);
    expect(second?.opacity).toBe(0.4);
    expect(second?.points.slice(0, 2)).toEqual(first?.points.slice(-2));
  });

  it('한도에 이르면 쓰지도 잇지도 못한다', async () => {
    const dots = Array.from({ length: 19999 }, () => ({ type: 'rect', x: 1, y: 1, w: 9, h: 9 }));
    const joined = Array.from({ length: 1005 }, (_, index) => ({ clientX: 110 + (index % 2) * 50, clientY: 60 }));
    const seen = await same({ objects: dots, steps: [
      down(200, 200), move(1, 1, { getCoalescedEvents: () => joined }), up(), ...stroke([200, 200]),
      choose('tool', 'text'), down(200, 200), up(), write('넘침'), commit,
    ] });
    expect(seen.log.filter((entry) => entry === '한도')).toHaveLength(2);
    expect(last(seen.shots).objects).toHaveLength(20000);
  }, 60000);
});

describe('쓰지 않는 때', () => {
  const nothing = async (...steps: Step[]) => {
    const seen = await same({ steps });
    expect(last(seen.shots).objects).toEqual([]);
  };

  it('손가락 · 마우스 오른쪽 · 떠 있는 펜 · 쓰기를 끈 때', async () => {
    await nothing(down(200, 200, { pointerType: 'touch' }), down(200, 200, { pointerType: 'mouse', button: 2, buttons: 2 }), down(200, 200, { buttons: 0 }), up());
    await nothing(({ ink }) => ink.enable(false), down(200, 200), move(220, 220), up());
    await nothing(({ ink }) => { ink.destroy(); ink.fit(); }, down(200, 200), up());
  });

  it('쓰는 중에 온 다른 펜은 받지 않는다', async () => {
    const other = { pointerId: 2 };
    const seen = await same({ steps: [down(200, 200, { pointerId: 99 }), down(300, 300, other), move(310, 310, other), up(0, 0, other), move(220, 220, { pointerId: 99 }), up(0, 0, { pointerId: 99 })] });
    expect(last(seen.shots).objects).toHaveLength(1);
  });

  it('떨어진 것을 놓치면 선을 끝내고, 누름 없이 다시 닿으면 새 선을 쓴다', async () => {
    const seen = await same({ steps: [down(200, 200), move(220, 220), move(230, 230, { buttons: 0, pressure: 0 }), move(240, 240), move(260, 260), pen('cancel', 0, 0)] });
    expect(last(seen.shots).objects).toHaveLength(2);
  });
});

describe('지우개', () => {
  it('닿은 것을 모두 지우고 한 번에 되돌린다', async () => {
    const seen = await same({ objects: EVERY_KIND, steps: [choose('tool', 'erase'), choose('eraser', 'large'), down(105, 55), move(105, 55), move(355, 305), up(), undo] });
    expect(seen.shots[6]?.objects).toHaveLength(2);
    expect(last(seen.shots).objects).toEqual(EVERY_KIND);
  });

  it('펜의 지우개 단추로 닿으면 그때만 지운다', async () => {
    const button = { button: 5, buttons: 32 };
    const seen = await same({ objects: EVERY_KIND, steps: [down(105, 55, button), move(110, 60, button), up(), ...stroke([400, 400], [420, 420])] });
    expect(last(seen.shots).objects).toHaveLength(4);
  });
});

describe('글', () => {
  it('누른 자리에 칸을 띄우고 40자까지 넣는다', async () => {
    const zoomed = () => vi.stubGlobal('fomsUiZoom', () => 0.8);
    const seen = await same({ before: zoomed, steps: [choose('tool', 'text'), choose('color', '#1c62d6'), down(300, 400), up(), write(`  ${'가'.repeat(50)} `), commit, commit] });
    expect(seen.shots[4]?.text).toContain('left: 363px');
    expect(last(seen.shots).objects).toEqual([{ type: 'text', x: 400, y: 700, text: '가'.repeat(40), fill: '#1c62d6', fontSize: 38 }]);
  });

  it('빈 글 · 버린 글 · 끊긴 누름은 넣지 않고, 도구를 바꾸면 쓰던 글을 넣는다', async () => {
    const drop: Step = ({ ink }) => ink.dropText();
    const seen = await same({ before: () => vi.stubGlobal('fomsUiZoom', () => -1), steps: [
      choose('tool', 'text'), down(101, 51), pen('cancel', 0, 0), down(101, 51), up(), write('  '), commit, down(300, 300), up(), write('버림'), drop, drop,
      down(300, 300), up(), write('남김'), choose('tool', 'pen'), choose('tool', 'text'), down(300, 300), up(), write('닫힘'), ({ ink }) => ink.destroy(),
    ] });
    expect(last(seen.shots).objects).toHaveLength(1);
  });

  it('글 칸이 없는 화면에서도 멈추지 않는다', async () => {
    const seen = await same({ opts: { text: null, onChange: undefined }, steps: [choose('tool', 'text'), down(300, 300), up(), commit, ({ ink }) => { ink.dropText(); ink.destroy(); }] });
    expect(last(seen.shots).objects).toEqual([]);
  });
});

it('고를 수 없는 값은 그대로 두고, 고른 굵기와 지우개는 남긴다', async () => {
  const picks: Parameters<typeof choose>[] = [
    ['tool', 'brush'], ['color', '#123456'], ['color', '#000000'], ['width', 0.25], ['width', 0.1], ['width', 9.05], ['width', 3.333], ['width', '3'], ['width', NaN], ['width', 2.5],
    ['eraser', 'huge'], ['eraser', 'small'], ['wmode', 'oval'], ['tool', 'white'], ['width', 44], ['tool', 'marker'], ['color', '#000000'],
  ];
  const seen = await same({ steps: picks.map((pick) => choose(...pick)) });
  expect(seen.shots[10]?.marks.slice(5, 8)).toEqual(['#000000', 2.5, 'normal']);
  expect(JSON.stringify(last(seen.log))).toContain('small');
});

describe('그림으로 뽑기', () => {
  it('갈래마다 차례대로 그린다', async () => {
    const seen = await same({ objects: EVERY_KIND, steps: [png] });
    expect(seen.log).toContainEqual(['그림', 'image/png', 6]);
    expect(JSON.stringify(seen.log)).toContain('["캔버스1","toBlob",2956,2000,"image/png"]');
  });

  it('세로로 긴 큰 도면은 긴 쪽을 줄인다', async () => {
    const seen = await same({ objects: EVERY_KIND, picture: [3000, 6000], steps: [png] });
    expect(JSON.stringify(seen.log)).toContain('"toBlob",1478,2956');
  });

  it('줄여서 띄운 도면(긴 쪽 1,920)은 선이 흐려지지 않게 크게 뽑고, 원래 작은 도면은 그 크기로 뽑는다', async () => {
    for (const [picture, size] of [[[1920, 1357], '"toBlob",2956,'], [[1357, 1920], ',2956,"image/png"'], [[1400, 990], '"toBlob",1400,']] as const) {
      const seen = await same({ objects: EVERY_KIND, picture: [...picture], steps: [png] });
      expect(JSON.stringify(seen.log)).toContain(size);
    }
  });

  it('그리지 못하는 기기에서는 null 을 준다', async () => {
    const seen = await same({ noPaper: true, steps: [png] });
    expect(last(seen.log.slice(0, -1))).toEqual(['그림', undefined, undefined]);
    await same({ steps: [({ ink, log }) => {
      vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation(() => { throw new Error('잠김'); });
      return png({ ink, log } as never);
    }] });
  });
});

it('태블릿 앱과 돋보기가 쓰는 안쪽도 같다', async () => {
  const seen = await same({ steps: [({ ink, stage, log }) => {
    const inside = ink.native();
    const { s } = inside;
    log.push([inside.stage === stage, inside.full(), s.tool, s.px]);
    inside.push();
    const touching = { obj: inside.startObj([10, 20]) };
    s.objs.push(touching.obj);
    log.push(inside.addPoint(touching, [30, 40]), inside.addPoint(touching, [30, 40.5]));
    s.svg?.appendChild(inside.draw(touching.obj, 0));
    inside.changed();
    inside.paint();
  }] });
  expect(last(seen.shots).objects).toEqual([line([10, 20, 30, 40])]);
});

describe('이어 붙은 부품', () => {
  const setUp = async (bridge?: object) => {
    vi.resetModules();
    const { offer } = await import('../../../frontend/shell/hub');
    const { createInk, onInkMade } = await import('../../../frontend/production_floor/pen/ink');
    const log: unknown[] = [];
    const watch = (name: string, more: InkWatch = {}) => (ink: Ink, opts: InkOptions): InkWatch => {
      log.push([name, ink.get('tool'), opts === options]);
      return { changed: () => log.push(`${name} 바뀜`), enabled: () => log.push(`${name} 켬`), chosen: () => log.push(`${name} 고름 ${ink.get('tool')}`), closing: () => log.push(`${name} 닫힘 ${stage.childElementCount}`), ...more };
    };
    offer('FomsPenNative', bridge ?? { made: watch('앱', { takes: (event) => event.pointerType === 'pen' }) });
    const stage = document.createElement('div');
    const img = document.createElement('img');
    Object.defineProperties(img, { complete: { value: true }, naturalWidth: { value: 100 }, naturalHeight: { value: 50 } });
    const options: InkOptions = { stage, img, onChange: () => log.push('화면 바뀜') };
    onInkMade(watch('돋보기'));
    onInkMade(() => undefined);
    const ink = createInk(options);
    await ink.mount([]);
    return { ink, log, stage };
  };
  const point = (stage: HTMLElement, type: string, pointerType: string): void => {
    const event = new Event(type);
    for (const [name, value] of Object.entries({ pointerId: 1, pointerType, button: 0, buttons: 1, clientX: 0, clientY: 0 })) Object.defineProperty(event, name, { value });
    stage.dispatchEvent(event);
  };

  it('앱이 먼저 붙고, 닫을 때는 나중에 붙은 것부터 부른다', async () => {
    const { ink, log } = await setUp();
    ink.enable(true);
    ink.set('tool', 'arrow');
    ink.destroy();
    expect(log).toEqual([['앱', 'pen', true], ['돋보기', 'pen', true], '화면 바뀜', '앱 바뀜', '돋보기 바뀜', '앱 켬', '돋보기 켬', '앱 고름 arrow', '돋보기 고름 arrow', '돋보기 닫힘 2', '앱 닫힘 2']);
  });

  it('앱이 맡은 펜으로는 쓰지 않고 마우스로는 쓴다', async () => {
    const { ink, stage } = await setUp();
    ink.enable(true);
    point(stage, 'pointerdown', 'pen');
    point(stage, 'pointermove', 'pen');
    expect(ink.inking()).toBe(false);
    point(stage, 'pointerdown', 'mouse');
    expect(ink.inking()).toBe(true);
  });

  it('붙을 것을 내놓지 않은 앱 다리는 건너뛴다', async () => {
    const { log } = await setUp({ state: () => null });
    expect(log[0]).toEqual(['돋보기', 'pen', true]);
  });
});
