/** 태블릿 앱의 펜을 잇는 다리(`pen/native.ts`)를 옛 `foms-production-pen-native.js` 와 견준다. */
import { describe, expect, it } from 'vitest';
import { MAX_OBJS } from '../../../frontend/production_floor/pen/ink-board';
import type { Ink, InkOptions, Tool } from '../../../frontend/production_floor/pen/types';
import {
  type Step, ask, enable, frame, last, magnify, old, place, play, ready, requests, runOld, same, say, toApp,
} from './native-scene';
import { down, move, up } from './pen-scene';

const choose = (name: 'tool' | 'color' | 'width' | 'wmode', value: string | number): Step => ({ ink }) => ink.set(name, value);
const stroke = (id: unknown, ...pts: unknown[]): Step => say({ t: 'stroke', id, pts });
const feed = (kind: string, x: unknown, y: unknown): Step => say({ t: 'feed', kind, x, y });
const byPen = (step: typeof down, x: number, y: number, more?: object): Step => step(x, y, more as never) as unknown as Step;
const close: Step = ({ ink }) => ink.destroy();
const opened = [ready(), enable];
const RED = '#e11d1d';
const VIEW = { rect: { x: 10, y: 20, w: 300, h: 200 }, fx: 400, fy: 300, fw: 150, fh: 100, zoom: 3 };
const kinds = (seen: Parameters<typeof toApp>[0]): string[] => toApp(seen).map(({ t }) => t);
const objects = ({ shots }: Awaited<ReturnType<typeof play>>) => last(shots).state?.objs ?? [];

describe('앱에 알리기', () => {
  it('앱이 없거나 약속 번호가 다르면 아무것도 하지 않는다', async () => {
    for (const app of [null, { proto: 2 }]) {
      const seen = await same({ app, steps: [ready(), enable, byPen(down, 200, 200), byPen(move, 240, 240), byPen(up, 240, 240)] });
      expect(toApp(seen)).toEqual([]);
      expect(last(seen.shots).stage).toContain('<path');
    }
  });

  it('앱이 늦게 답하면 그때까지는 웹 펜으로 쓰고, 답한 뒤에 판을 알린다', async () => {
    const seen = await same({ steps: [enable, frame, byPen(down, 200, 200), byPen(move, 240, 240), byPen(up, 240, 240), stroke(1, [1, 1]), ready({ proto: 2 }), ready(), ready()] });
    expect(objects(seen)).toHaveLength(1);
    expect(kinds(seen)).toEqual(['hello', 'open']);
    expect(toApp(seen)[1]).toMatchObject({ tool: 'pen', base_w: 1478, base_h: 1000, dpr: 1.5, rect: { x: 100, y: 50, w: 739, h: 500 }, clip: { x: 120, y: 50, w: 700, h: 390 }, gate: { revive_px: 10 } });
  });

  it('앱이 글을 받지 못해도 웹은 그대로 쓴다', async () => {
    for (const broken of [undefined, {}, { postMessage: () => { throw new Error('닫힘'); } }]) {
      const seen = await same({ before: () => { old.FomsTabletNative = broken; }, steps: [...opened, stroke(1, [1, 1], [40, 40]), frame, frame] });
      expect(objects(seen)).toHaveLength(1);
    }
  });

  it('자리 · 도구 · 잠김이 바뀔 때만 알린다', async () => {
    const seen = await same({ steps: [
      ...opened, frame, frame, place({ svg: [100, -80, 1478, 1000] }), frame, frame, place({ svg: [900, 900, 10, 10] }), frame,
      choose('color', '#1c62d6'), choose('color', '#1c62d6'), choose('width', 3), ask(true), frame, frame, ask(false), frame, ({ ink }) => ink.enable(false), enable, close, frame, ready(),
    ] });
    expect(kinds(seen)).toEqual(['hello', 'open', 'rect', 'rect', 'tool', 'tool', 'lock', 'lock', 'lock', 'lock', 'close']);
    expect(toApp(seen)[3].clip).toEqual({ x: 900, y: 900, w: 0, h: 0 });
  });

  it('긴급 알림이나 이동 물음이 덮고 있으면 펜을 놓게 하고, 그때 쓰던 획은 받는다', async () => {
    const cover = (id: string, name: string): Step => () => { document.body.append(Object.assign(document.createElement('div'), { id, className: name })); };
    const uncover: Step = () => { document.querySelector('#foms-urgent-alert, .foms-floor-leave')?.remove(); };
    const seen = await same({ steps: [...opened, cover('foms-urgent-alert', ''), frame, stroke(1, [1, 1], [40, 40]), uncover, frame, cover('', 'foms-floor-leave'), frame, uncover, frame] });
    expect(toApp(seen).filter(({ t }) => t === 'lock').map(({ on }) => on)).toEqual([true, false, true, false]);
    expect(objects(seen)).toHaveLength(1);
  });

  it('앱이 다시 답하면 다음 프레임을 기다리지 않고 달라진 자리를 알린다', async () => {
    expect(kinds(await same({ steps: [...opened, place({ svg: [0, 0, 500, 400] }), ready()] }))).toEqual(['hello', 'open', 'rect']);
  });

  it('도구마다 앱이 아는 이름과 모양으로 알린다', async () => {
    const tools: Tool[] = ['marker', 'arrow', 'erase', 'text', 'white'];
    const seen = await same({ steps: [...opened, ...tools.map((tool) => choose('tool', tool)), choose('wmode', 'rect'), choose('tool', 'pen')] });
    expect(toApp(seen).slice(2).map(({ tool, alpha }) => [tool, alpha < 1])).toEqual([['marker', true], ['arrow', false], ['eraser', false], ['text', false], ['pen', false], ['arrow', false], ['pen', false]]);
  });

  it('돋보기를 켜고 끄고 옮기면 판을 다시 알린다', async () => {
    const moved = { ...VIEW, fx: 500 };
    const seen = await same({ steps: [...opened, magnify(VIEW), frame, frame, place({ svg: [0, 0, 10, 10] }), frame, choose('width', 8), magnify(moved), frame, magnify(null), frame] });
    expect(kinds(seen)).toEqual(['hello', 'open', 'open', 'tool', 'open', 'open']);
    expect(toApp(seen)[2]).toMatchObject({ rect: VIEW.rect, clip: VIEW.rect, base_w: 150, base_h: 100, width: 1.25 });
  });
});

describe('앱이 그린 획', () => {
  it('판에 넣고, 화면에 그려진 다음에 답한다', async () => {
    const early = await same({ steps: [...opened, stroke(7, [10, 10], [10.2, 10.1], [60.04, 80], [9999, -5]), frame] });
    expect(kinds(early)).not.toContain('ack');
    const seen = await same({ steps: [...opened, stroke(7, [10, 10], [10.2, 10.1], [60.04, 80], [9999, -5]), frame, frame, stroke(8, ['20', '30'])] });
    expect(last(toApp(seen))).toEqual({ t: 'ack', id: 7 });
    expect(objects(seen).map(({ points }) => points)).toEqual([[10, 10, 60, 80, 1478, 0], [20, 30, 20.5, 30.5]]);
  });

  it('같은 번호가 다시 오면 답만 하고, 예순넷이 넘으면 앞의 번호를 잊는다', async () => {
    const many = Array.from({ length: 64 }, (_, nth) => stroke(nth + 2, [nth, nth], [nth + 20, nth]));
    const seen = await same({ steps: [...opened, stroke(1, [5, 5], [50, 50]), stroke(1, [5, 5], [50, 50]), ...many, stroke(1, [5, 5], [50, 50]), stroke(65, [5, 5])] });
    expect(objects(seen)).toHaveLength(66);
    expect(toApp(seen).filter(({ t }) => t === 'ack')).toEqual([{ t: 'ack', id: 1 }, { t: 'ack', id: 65 }]);
  });

  it('읽을 수 없는 획과, 잠겼거나 닫힌 때에 온 획은 버린다', async () => {
    const seen = await same({ steps: [
      ready(), stroke(1, [1, 1], [50, 50]), enable, stroke('2', [1, 1]), stroke(2.5, [1, 1]), stroke(3), say({ t: 'stroke', id: 3, pts: 'x' }), stroke(4, null, ['a', 1], [1]), stroke(5, null, [1, 1], [null, 9]),
      ask(true), stroke(6, [1, 1]), ask(false), ({ ink }) => ink.enable(false), stroke(7, [1, 1]), frame, frame,
    ] });
    expect(objects(seen)).toHaveLength(1);
    const gone = await same({ steps: [...opened, close, stroke(1, [1, 1]), feed('down', 200, 200)] });
    expect(last(gone.shots).state).toMatchObject({ ready: true, open: false, objs: null });
  });

  it('형광펜과 화이트 붓은 그 모양으로, 다른 도구를 골랐으면 펜으로 넣고 도구는 그대로 둔다', async () => {
    const line: [number, number][] = [[10, 10], [80, 90]];
    let nth = 0;
    const each = (tool: Tool): Step[] => [choose('tool', tool), stroke(nth += 1, ...line), ({ ink, log }) => log.push([ink.get('tool')])];
    const seen = await same({ steps: [...opened, ...each('marker'), ...each('arrow'), ...each('white'), choose('wmode', 'rect'), stroke(9, ...line)] });
    expect(objects(seen).map(({ type, stroke: color }) => [type, color])).toEqual([['pen', '#ffd400'], ['pen', RED], ['pen', '#ffffff'], ['pen', RED]]);
    expect(seen.log).toContainEqual(['arrow']);
  });

  it('판이 가득 차면 알리고 답하지 않는다', async () => {
    const full = Array.from({ length: MAX_OBJS }, () => ({ type: 'pen', points: [1, 1, 9, 9], stroke: RED, strokeWidth: 5 }));
    const seen = await same({ objects: full, steps: [...opened, stroke(1, [1, 1], [50, 50]), frame, frame] });
    expect(seen.log).toContainEqual(['한도']);
    expect(kinds(seen)).toEqual(['hello', 'open']);
  });

  it('선이 길어 나뉘어도 모두 붙이고, 그린 것이 흐트러졌으면 다시 그린다', async () => {
    const long = Array.from({ length: 1100 }, (_, nth) => [nth, (nth % 2) * 20]);
    const seen = await same({ steps: [...opened, stroke(1, ...long), ({ stage }) => stage.querySelector('svg')?.firstElementChild?.remove(), stroke(2, [1, 1], [50, 50])] });
    expect(objects(seen).length).toBeGreaterThan(2);
    expect(last(seen.shots).stage.match(/<g/g)).toHaveLength(objects(seen).length);
  });

  it('돋보기 칸에서 쓴 획은 틀만큼 옮기고 가늘게 넣는다', async () => {
    const seen = await same({ steps: [...opened, magnify(VIEW), stroke(1, [10, 10], [10.1, 10], [100, 999])] });
    expect(objects(seen)).toEqual([expect.objectContaining({ points: [410, 310, 410.1, 310, 500, 400], strokeWidth: 1.25 })]);
  });
});

describe('앱이 넘긴 펜 사건', () => {
  it('화살표는 진짜 펜처럼 판에 보낸다', async () => {
    const seen = await same({ steps: [...opened, choose('tool', 'arrow'), feed('down', 200, '200'), feed('move', 300, 260), feed('hover', 1, 1), feed('move', 'x', 1), feed('up', 300, 260)] });
    expect(objects(seen)).toEqual([expect.objectContaining({ type: 'arrow', points: [199.9, 300, 399.9, 420] })]);
  });

  it('돋보기가 켜져 있으면 돋보기에 넘긴다', async () => {
    const seen = await same({ steps: [...opened, magnify(VIEW), feed('down', 20, 30), feed('move', 21, 30), feed('up', 21, 30)] });
    expect(seen.log.filter(([what]) => what === '돋보기로').map(([, type, init]) => [type, (init as PointerEventInit).button, (init as PointerEventInit).pointerId])).toEqual([['pointerdown', 0, 9001], ['pointermove', -1, 9001], ['pointerup', 0, 9001]]);
  });

  it('돋보기가 고장 나도 다음 글을 받고, 앱이 맡은 펜은 계속 막는다', async () => {
    const broken: Step = () => { Object.assign(old.FomsPenMag, { feed: () => { throw new Error('고장'); } }); };
    const seen = await same({ steps: [...opened, magnify(VIEW), broken, feed('down', 20, 30), magnify(null), byPen(down, 200, 200), stroke(1, [1, 1], [50, 50])] });
    expect(objects(seen)).toHaveLength(1);
  });
});

describe('앱이 맡은 펜', () => {
  const pressed = (pointerType = 'pen') => ({ pointerId: 5, pointerType, pressure: 0.5, buttons: 1, button: 0, type: 'pointerdown' }) as PointerEvent;
  const judge: Step = ({ touch, log }) => log.push(['닿음', touch.down(pressed()), touch.move(pressed(), null), touch.down(pressed('mouse')), touch.move({ ...pressed(), pressure: 0, buttons: 0 }, { id: 5 } as never)]);
  const answers = (seen: Awaited<ReturnType<typeof play>>) => seen.log.filter(([what]) => what === '닿음').map((row) => row.slice(1));

  it('웹은 그 펜으로 쓰지 않고, 잠기거나 돋보기를 켠 동안에는 웹이 받는다', async () => {
    const seen = await same({ steps: [enable, judge, ready(), judge, ask(true), judge, ask(false), magnify(VIEW), judge, magnify(null), judge, byPen(down, 200, 200), byPen(move, 260, 260), byPen(up, 260, 260)] });
    expect(answers(seen).map(([first]) => first)).toEqual(['ok', 'no', 'ok', 'ok', 'no']);
    expect(objects(seen)).toEqual([]);
  });

  it('쓰는 화면보다 다리를 늦게 받아도 이어진다', async () => {
    const seen = await same({ bridgeLast: true, steps: [...opened, judge, byPen(down, 200, 200), byPen(up, 200, 200), stroke(1, [1, 1], [50, 50])] });
    expect(answers(seen)[0]?.[0]).toBe('no');
    expect(objects(seen)).toHaveLength(1);
  });

  it('앱이 답하기 전에 쓰던 선은 끝까지 쓴다', async () => {
    const seen = await same({ steps: [enable, byPen(down, 200, 200), ready(), byPen(move, 260, 260), byPen(up, 260, 260), byPen(down, 200, 200), byPen(up, 200, 200)] });
    expect(objects(seen)).toHaveLength(1);
  });
});

describe('진단과 이상한 글', () => {
  const diag = (...strokes: unknown[]): Step => say({ t: 'diag', strokes });

  it('판이 닫혀 있어도 틀린 칸을 빼고 스무 획씩 보낸다', async () => {
    const wide = Object.fromEntries(Array.from({ length: 45 }, (_, nth) => [`k${String.fromCharCode(97 + (nth % 26))}${nth > 25 ? 'b' : ''}`, nth]));
    const odd = { n: 3, up: true, off: false, src: 'app', BAD: 1, toolongname: 1, word: '큰 글', big: 2e6, inf: Infinity, nil: null, list: [1, 2], mixed: [1, 'a'], far: Array(65).fill(1) };
    const seen = await same({ noBoard: true, answers: ['cut', 'odd'], before: () => { old.fomsCsrfToken = () => '표'; }, steps: [
      ready({ app: '0.4.3' }), diag(odd, null, [], { BAD: 1 }, wide, ...Array.from({ length: 30 }, (_, n) => ({ n }))), say({ t: 'diag', strokes: 'x' }), diag({ n: 1 }),
    ] });
    const sent = requests(seen);
    expect(sent.map(({ url, body }) => [url, body.dev, body.strokes.length])).toEqual([20, 12, 1].map((count) => ['/api/production/pen-log', { src: 'app', app: '0.4.3' }, count]));
    expect(sent[0]?.body.strokes[0]).toEqual({ n: 3, up: 1, off: 0, src: 'app', list: [1, 2] });
    expect(Object.keys(sent[0]?.body.strokes[1])).toHaveLength(40);
    expect(sent[0]?.headers['X-CSRFToken']).toBe('표');
  });

  it('공용 저장 함수가 있으면 그것으로 보내고, 모르는 앱 이름은 적지 않는다', async () => {
    const seen = await same({ noBoard: true, before: () => { old.fomsMutationFetch = (url: string, options: RequestInit) => old.fetch(`공용 ${url}`, options); }, steps: [ready({ app: '큰 앱' }), diag({ n: 1 })] });
    expect(requests(seen)[0]).toMatchObject({ url: '공용 /api/production/pen-log', body: { dev: { src: 'app' } } });
    expect(requests(seen)[0]?.body.dev).not.toHaveProperty('app');
  });

  it('글로 온 것도 읽고, 읽을 수 없는 것은 버린다', async () => {
    const seen = await same({ steps: [say('{깨짐'), say(null), say(3), say('null'), say({}), say({ t: 'what' }), say('{"t":"ready","proto":1}'), enable, say({ t: 'stroke', id: 1, pts: [[1, 1], [50, 50]] })] });
    expect(kinds(seen)).toEqual(['hello', 'open']);
    expect(objects(seen)).toHaveLength(1);
  });
});

describe('한 문서에 남아 있기', () => {
  const startAgain: Step = async () => (await import('../../../frontend/production_floor/pen/native')).startNative();

  it('다시 불러도 한 번만 잇는다', async () => {
    const seen = await play('new', { steps: [startAgain, ...opened, startAgain, stroke(1, [1, 1], [50, 50])] });
    expect(kinds(seen)).toEqual(['hello', 'open']);
    expect(objects(seen)).toHaveLength(1);
  });

  async function openBoard(create: (opts: InkOptions) => Ink): Promise<Ink> {
    const stage = document.querySelector('#stage') as HTMLElement;
    const img = document.createElement('img');
    for (const [name, value] of Object.entries({ complete: true, naturalWidth: 2956, naturalHeight: 2000 })) Object.defineProperty(img, name, { value });
    const board = create({ stage, img });
    await board.mount([]);
    board.enable(true);
    return board;
  }

  /** 도면의 '최종 확인' 화면에서 앱으로 한 획을 쓰고 나온 것과 같다. */
  const writeOnOldBoard: Step = async ({ say: tell, log }) => {
    const board = await openBoard(old.FomsPenInk.create);
    tell({ t: 'stroke', id: 1, pts: [[1, 1], [50, 50]] });
    log.push(['옛 판', board.objects().length]);
    board.destroy();
  };
  const loadOld = (): void => runOld('pen-white', 'pen-erase', 'pen-touch', 'pen-live', 'pen-ink', 'pen-native');

  it('옛 다리가 뒤에 와도 새 판과 옛 판이 저마다 앱의 획을 받고, 진단은 한 번만 간다', async () => {
    const openNewBoard: Step = async () => { await openBoard((await import('../../../frontend/production_floor/pen/ink')).createInk); };
    const seen = await play('new', { noBoard: true, steps: [
      ready(), loadOld, ready(), writeOnOldBoard, openNewBoard, stroke(1, [1, 1], [50, 50]), say({ t: 'diag', strokes: [{ n: 1 }] }), ready({ rec: 1 }),
    ] });
    expect(seen.log).toContainEqual(['옛 판', 1]);
    expect(objects(seen)).toHaveLength(1);
    expect(requests(seen).map(({ url }) => url)).toEqual(['/api/production/pen-log', '/api/production/pen-rec/state']);
    // 옛 다리가 옛 녹화 스크립트까지 받으면 띠가 둘이 된다.
    expect(document.querySelector('script[src="/r.js"]')).toBeNull();
  });

  it('옛 다리가 먼저 와 있어도 앞의 것을 이어 부른다', async () => {
    const seen = await play('new', { before: loadOld, steps: [...opened, stroke(1, [1, 1], [50, 50]), say({ t: 'diag', strokes: [{ n: 1 }] }), close, writeOnOldBoard] });
    expect(seen.log).toContainEqual(['옛 판', 1]);
    expect(requests(seen)).toHaveLength(1);
    expect(toApp(seen).filter(({ t }) => t === 'open')).toHaveLength(2);
  });
});
