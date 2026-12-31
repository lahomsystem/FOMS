/** 크게 보기에서 도면에 쓴 기록을 보이는 일과 쓰기 스크립트를 받는 일을 옛 `parts-viewer` 와 견준다. */
import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import type { Log } from './browser';
import { type Scene, type Step, changed, click, fire, key, plain, play, same, together } from './home-screen';

const VIEWER = { 'parts-viewer': () => import('../../../frontend/production_floor/board/viewer').then((module) => module.startViewer()) };
const PAGES = JSON.parse(readFileSync('tests/frontend/production_floor/pages/scripts.json', 'utf8')) as Record<string, string[]>;
/** 누구 기록인지 고르는 단추가 없는 화면. [생산 기록 | 원본]만 고른다. */
const WITHOUT_OWNERS = (PAGES['board-lead'] ?? []).filter((name) => name !== 'pen-owners');
const PICK = '<button data-pp-show="note" type="button">생산 기록</button><button data-pp-show="orig" type="button">원본</button>';

const look = (steps: Step[], more: Partial<Scene> = {}) => same({ page: 'board-lead', swap: VIEWER, answers: [], steps, ...more });
const open = (nth: number): Step => click('[data-pp-open]', nth);
const card = (nth: number): HTMLElement => document.querySelectorAll<HTMLElement>('[data-pp-card]')[nth] as HTMLElement;
const picture = (): string | null => need(document, '[data-pp-v-img]').getAttribute('src');
const writer = (): HTMLElement => need(document, '[data-pp-pmeta]');
const update = fire(() => document, () => new CustomEvent('foms:part-card-updated'));

function setPen(pen: object): void {
  const holder = need(document, '[data-foms-parts-config]');
  const cfg = JSON.parse(holder.getAttribute('data-foms-parts-config') ?? '{}') as object;
  holder.setAttribute('data-foms-parts-config', JSON.stringify({ ...cfg, pen: { can_write: true, first: true, on: true, ...pen } }));
}

/** 0 은 기록이 있는 장, 1 은 합친 그림이 지워진 장, 2 는 도면이 바뀌어 앞 기록만 남은 장. */
function writeNotes(pen: object = {}): void {
  setPen(pen);
  need(document, '[data-pp-pshow]').innerHTML = PICK;
  const note = { 'data-note-v': '3', 'data-note-by': '시험재단', 'data-note-at': '12.15 10:00' };
  for (const [name, value] of Object.entries(note)) for (const nth of [0, 1]) card(nth).setAttribute(name, value);
  card(0).setAttribute('data-note-url', '/note/0.png');
  card(1).setAttribute('data-note-url', '');
  card(2).setAttribute('data-note-old', '1');
}

describe('생산 기록과 원본', () => {
  const without = { scripts: WITHOUT_OWNERS };

  it('기록이 있는 장은 기록부터 보이고 원본으로 바꿔 본다', async () => {
    const shown: unknown[] = [];
    const note: Step = () => { shown.push(picture()); };
    await look([open(0), note, click('[data-pp-show="orig"]'), note, click('[data-pp-show="note"]')], { ...without, before: () => writeNotes() });
    expect(shown.slice(2)).toEqual(['/note/0.png', card(0).getAttribute('data-view-url')]);
    expect(writer().textContent).toBe('시험재단 12.15 10:00');
    expect(need(document, '[data-pp-pen-open]').textContent).toBe('기록 고치기');
    expect(document.querySelector('[data-pp-sheet] .pp-pdot')).not.toBeNull();
  });

  it('원본부터 보는 사람에게는 원본을 띄운다', async () => {
    await look([open(0)], { ...without, before: () => writeNotes({ first: false }) });
    expect(picture()).toBe(card(0).getAttribute('data-view-url'));
  });

  it('합친 그림이 지워졌으면 원본만 보인다', async () => {
    await look([open(1), click('[data-pp-show="note"]')], { ...without, before: () => writeNotes() });
    expect(picture()).toBe(card(1).getAttribute('data-view-url'));
    expect(need(document, '[data-pp-pshow]').hidden).toBe(true);
  });

  it('도면이 바뀌어 앞 기록만 남았으면 그렇다고 알린다', async () => {
    await look([open(2)], { ...without, before: () => writeNotes() });
    expect(writer().textContent).toContain('도면이 바뀌었어요');
    expect(need(document, '[data-pp-pen-open]').textContent).toBe('기록 쓰기');
  });

  it('기록이 없는 장으로 가면 쓴 사람이 사라진다', async () => {
    await look([open(0), open(3)], { ...without, before: () => writeNotes() });
    expect(writer().hidden).toBe(true);
  });

  it('쓸 수 없는 화면과 머리 줄이 없는 화면도 같다', async () => {
    await look([open(0), open(2)], { ...without, before: () => { writeNotes(); need(document, '[data-pp-pen-open]').remove(); } });
    const seen = await look([open(0), open(2)], { ...without, before: () => {
      writeNotes();
      const bar = need(document, '[data-pp-pbar]');
      bar.removeAttribute('data-pp-pbar');
    } });
    expect(changed(seen)).toEqual([true, true]);
  });

  it('누구 기록인지 고르는 화면에서는 그 고르기에 맡긴다', async () => {
    const seen = await look([open(0), open(1), open(2), open(3)], { before: () => writeNotes() });
    expect(changed(seen)).toEqual([true, true, true, true]);
  });

  it('영어 화면에서는 쓴 사람을 옮기지 않게 표시한다', async () => {
    const scene = { page: 'board-english', before: () => writeNotes() };
    await look([open(0)], scene);
    expect(writer().getAttribute('translate')).toBe('no');
    await look([open(0), open(3)], scene);
    expect(writer().hasAttribute('translate')).toBe(false);
  });
});

/** 태그를 붙이는 대신 적어 두고, `answer` 가 정한 대로 받은 척한다. */
function catchScripts(log: Log, answer: (nth: number) => 'load' | 'error' | null): void {
  let count = 0;
  let byParts = false;
  const receive = (tag: unknown): void => {
    const src = (tag as Element).getAttribute('src')?.replace(/\?.*/, '') ?? '';
    const part = /-pen-(live|erase|white|ink|touch|mag|mag-fwd)\.js$/.exec(src)?.[1];
    // 옛것은 펜 부품 여덟을 차례로 받고 새것은 한 묶음으로 받는다. 받기 시작한 때를 한 번만 적고, 답은 마지막 것에만 정한다.
    if (part) byParts = true;
    if (part === 'live' || (!part && !byParts)) queueMicrotask(() => { log.push(['script', src.replace('-pen-live.js', '-pen.js')]); });
    const told = part ? 'load' : answer(count++);
    if (told) queueMicrotask(() => { (tag as Element).dispatchEvent(new Event(told)); });
  };
  vi.spyOn(document.head, 'appendChild').mockImplementation((tag) => { receive(tag); return tag; });
  vi.spyOn(document.head, 'append').mockImplementation((tag) => { receive(tag); });
}

interface Desk {
  editing: boolean;
  done: ((show: string | null) => void) | null;
}

/** 펜으로 쓰는 스크립트 흉내. 마지막 것까지 받으면 생긴다. */
function putPen(log: Log): Desk {
  const desk: Desk = { editing: false, done: null };
  Object.assign(window, { desk, FomsPen: {
    editing: () => desk.editing,
    cancel: () => { log.push(['cancel']); desk.editing = false; },
    start: (work: { done: Desk['done'] }) => { log.push(['start', plain(work)]); desk.done = work.done; desk.editing = true; },
  } });
  return desk;
}

const desk = (): Desk => (window as unknown as { desk: Desk }).desk;
const write = click('[data-pp-pen-open]');
const finish = (show: string | null): Step => () => { desk().editing = false; desk().done?.(show); };
const kinds = (log: Log, kind: string): unknown[][] => log.filter(([name]) => name === kind);

describe('기록 쓰기', () => {
  const loads = (log: Log): void => {
    writeNotes();
    catchScripts(log, (nth) => { if (nth === 0) putPen(log); return 'load'; });
  };

  it('크게 보기를 열 때 스크립트를 미리 받고, 누르면 바로 연다', async () => {
    const opened = await look([open(0)], { before: loads });
    expect([kinds(opened.log, 'script').length, kinds(opened.log, 'start').length]).toEqual([1, 0]);
    const seen = await look([open(0), write], { before: loads });
    expect(kinds(seen.log, 'script').map(([, src]) => src)).toEqual(['/static/js/production/foms-production-pen.js']);
    expect(kinds(seen.log, 'start').length).toBe(1);
  });

  it('두 번 잇달아 눌러도 한 번만 받고, 다 받은 뒤에는 바로 연다', async () => {
    const seen = await look([open(0), together(write, write), finish('note'), write], { before: loads });
    expect([kinds(seen.log, 'script').length, kinds(seen.log, 'start').length]).toEqual([1, 2]);
  });

  it('못 받으면 다시 누를 수 있다', async () => {
    const seen = await look([open(0), write, write], { before: (log) => {
      writeNotes();
      catchScripts(log, (nth) => { if (nth === 2) putPen(log); return nth < 2 ? 'error' : 'load'; });
    } });
    expect([kinds(seen.log, 'script').length, kinds(seen.log, 'start').length]).toEqual([3, 1]);
    expect(need<HTMLButtonElement>(document, '[data-pp-pen-open]').disabled).toBe(false);
  });

  it('받는 사이 창을 닫거나 장을 넘기면 열지 않는다', async () => {
    for (const leave of [click('[data-pp-v-close]'), open(3)]) {
      const seen = await look([open(0), together(write, leave)], { before: loads });
      expect(kinds(seen.log, 'start')).toEqual([]);
    }
  });

  it('받는 중에 다른 장에서 눌러도 스크립트는 한 번만 받는다', async () => {
    const enable: Step = () => { need<HTMLButtonElement>(document, '[data-pp-pen-open]').disabled = false; };
    const seen = await look([open(0), together(write, open(3), enable, write)], { before: loads });
    expect([kinds(seen.log, 'script').length, kinds(seen.log, 'start').length]).toEqual([1, 1]);
  });

  it('쓰는 동안에는 다시 그리거나 닫지 않고, Escape 는 쓰기를 그만둔다', async () => {
    const seen = await look([
      open(0), write, () => { need(card(0), '.pp-item').textContent = '새 품목'; }, update, click('[data-pp-v-close]'), key('Escape'), update,
    ], { before: loads });
    expect(changed(seen).slice(3)).toEqual([false, false, false, true]);
    expect(kinds(seen.log, 'cancel').length).toBe(1);
  });

  it.each([['orig'], ['note'], [null]])('쓰기를 마치면 정한 그림(%s)을 보인다', async (show) => {
    for (const scripts of [undefined, WITHOUT_OWNERS]) {
      const seen = await look([open(0), write, finish(show)], { before: loads, ...(scripts ? { scripts } : {}) });
      expect(kinds(seen.log, 'start').length).toBe(1);
    }
    expect(picture()).toBe(show === 'orig' ? card(0).getAttribute('data-view-url') : '/note/0.png');
  });
});

describe('공장 태블릿 앱', () => {
  const inApp = (more: object, answer: 'load' | 'error' = 'load') => ({ before: (log: Log) => {
    Object.assign(window, { FomsTabletApp: { proto: 1 }, ...more });
    catchScripts(log, () => answer);
  } });

  it('화면을 열 때 앱의 펜을 잇는 스크립트를 받는다', async () => {
    for (const answer of ['load', 'error'] as const) {
      expect(kinds((await look([], inApp({}, answer))).log, 'script')).toEqual([['script', '/static/js/production/foms-production-pen-native.js']]);
    }
  });

  it('이미 받았거나 모르는 앱이거나 쓸 수 없는 화면이면 받지 않는다', async () => {
    expect(kinds((await look([], inApp({ FomsPenNative: { made: () => {} } }))).log, 'script')).toEqual([]);
    expect(kinds((await look([], inApp({ FomsTabletApp: { proto: 2 } }))).log, 'script')).toEqual([]);
    expect(kinds((await look([], { page: 'board-viewer', ...inApp({}) })).log, 'script')).toEqual([]);
  });

  it('도면 최종 확인 화면이 남긴 옛 펜이 있어도 새 펜과 새 다리를 받는다', async () => {
    const swap = VIEWER;
    const scene: Scene = { page: 'board-lead', swap, answers: [], steps: [open(0), write], before: (log) => {
      writeNotes();
      const start = vi.fn(() => false);
      Object.assign(window, { FomsTabletApp: { proto: 1 }, FomsPenNative: { attach: () => {} }, FomsPen: { start, editing: () => false } });
      catchScripts(log, (nth) => { if (nth === 1) putPen(log); return 'load'; });
    } };
    // 옛 화면은 이때 쓰기가 열리지 않았다. 새 화면만 본다.
    const seen = await play('new', scene);
    expect(kinds(seen.log, 'script').length).toBe(2);
    expect(kinds(seen.log, 'start').length).toBe(1);
  });
});
