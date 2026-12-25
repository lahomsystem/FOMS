/** 도면 위에 쓰는 판 하나를 만든다. 기록 좌표는 그림의 가로를 1478 로 본다. */
import { ask } from '../../shell/hub';
import * as eraser from './erase';
import { type Desk, changed, fit, full, paint } from './ink-board';
import { drawObject, drawable, svgNode } from './ink-draw';
import { clone, redo, remember, undo } from './ink-history';
import { addPoint, listenPen, startObject } from './ink-input';
import { toPng } from './ink-png';
import { commitText, dropText } from './ink-text';
import { createLive } from './live';
import type { Board, Choices, Ink, InkBridge, InkOptions, InkWatcher, Size, Tool } from './types';
import * as white from './white';

export { MAX_OBJS } from './ink-board';
export { MAX_NUMS } from './ink-input';

export const BASE_W = 1478;
export const COLORS: [string, string, string] = ['#e11d1d', '#1c62d6', '#000000'];
/** 펜 굵기 밀대의 범위. */
export const WIDTH = { min: 1, max: 9, step: 0.5 };

const TOOLS: Tool[] = ['pen', 'marker', 'text', 'arrow', 'erase', 'white'];
/** 서버는 밀대보다 가는 굵기까지 받고, 0.05 단위로 받는다. */
const THINNEST = 0.2;
/** 그림의 크기를 아직 모를 때 쓰는 가로와 세로의 비율. */
const USUAL_RATIO = 0.7;

const watchers: InkWatcher[] = [];

/** 판이 만들어질 때마다 부른다. 돌려준 것은 그 판이 바뀌거나 치워질 때 불린다. */
export function onInkMade(watch: InkWatcher): void {
  watchers.push(watch);
}

function emptyBoard(): Board {
  const s: Board = {
    objs: [], rev: 0, saved: 0, seq: 0, px: 1, hist: [], redo: [],
    tool: 'pen', color: COLORS[0], width: 5, mcolor: '', mwidth: 0, wwidth: 0, wmode: 'brush', eraser: eraser.load(),
    enabled: false, dead: false, active: null, svg: null, lastG: null,
    base: { w: BASE_W, h: Math.round(BASE_W * USUAL_RATIO) }, natural: { w: BASE_W, h: 0 }, textAt: null,
  };
  white.init(s);
  return s;
}

function whenLoaded(img: HTMLImageElement, ready: () => void): void {
  if (img.complete && img.naturalWidth) ready();
  else img.addEventListener('load', ready, { once: true });
}

type Note = Parameters<Ink['mount']>[1];

function baseOf(note: Note, natural: Size): Size {
  const w = Number(note?.base_w);
  const h = Number(note?.base_h);
  return w > 0 && h > 0 ? { w, h } : { w: BASE_W, h: Math.round((BASE_W * natural.h) / natural.w) };
}

function setUp(desk: Desk, objects: unknown, note: Note): void {
  const { s, opts: { img, stage } } = desk;
  s.natural = { w: img.naturalWidth || BASE_W, h: img.naturalHeight || Math.round(BASE_W * USUAL_RATIO) };
  s.base = baseOf(note, s.natural);
  s.objs = (Array.isArray(objects) ? objects as unknown[] : []).filter(drawable).map(clone);
  s.rev = s.saved = s.seq = 0;
  s.hist = [];
  s.redo = [];
  s.svg = svgNode('svg', {
    class: 'pp-ink', 'data-pp-ink': '', viewBox: `0 0 ${s.base.w} ${s.base.h}`, preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false',
  });
  stage.appendChild(s.svg);
  fit(desk);
  paint(desk);
}

/** 그림이 뜬 뒤에 받은 기록을 얹는다. 그 전에 판을 치웠으면 false 를 준다. */
function mount(desk: Desk, objects: unknown, note: Note): Promise<boolean> {
  return new Promise((resolve) => {
    whenLoaded(desk.opts.img, () => {
      if (!desk.s.dead) setUp(desk, objects, note);
      resolve(!desk.s.dead);
    });
  });
}

const penWidth = (value: unknown): boolean => typeof value === 'number' && value >= THINNEST && value <= WIDTH.max && Math.abs(value * 20 - Math.round(value * 20)) < 1e-6;

const ALLOWED: Partial<Record<keyof Choices, (value: string | number) => boolean>> = {
  tool: (value) => TOOLS.includes(value as Tool),
  color: (value) => COLORS.includes(value as string),
  width: penWidth,
  eraser: (value) => eraser.has(value),
};

/** 고를 수 없는 값은 그냥 둔다. */
function choose(desk: Desk, name: keyof Choices, value: string | number): void {
  const { s } = desk;
  if (white.set(s, name, value)) { commitText(desk); return; }
  if (!ALLOWED[name]?.(value)) return;
  commitText(desk);
  Object.assign(s, { [name]: value });
  if (name === 'eraser') eraser.save(String(value));
}

function takeDown({ s, live, opts: { text } }: Desk, stopPen: () => void): void {
  s.dead = true;
  s.active = null;
  if (text) {
    text.hidden = true;
    text.value = '';
  }
  stopPen();
  live.destroy();
  s.svg?.remove();
  s.svg = null;
}

function inkOf(desk: Desk, stopPen: () => void): Ink {
  const { s, opts, watches } = desk;
  return {
    mount: (objects, note) => mount(desk, objects, note),
    fit: () => fit(desk),
    toPng: () => toPng(s),
    undo: () => undo(desk),
    redo: () => redo(desk),
    destroy: () => {
      watches.slice().reverse().forEach((watch) => watch.closing?.());
      takeDown(desk, stopPen);
    },
    commitText: () => commitText(desk),
    dropText: () => dropText(desk),
    enable: (yes) => {
      s.enabled = yes;
      watches.forEach((watch) => watch.enabled?.());
    },
    set: (name, value) => {
      choose(desk, name, value);
      watches.forEach((watch) => watch.chosen?.());
    },
    get: (name) => white.get(s, name) as Choices[typeof name],
    canUndo: () => s.hist.length > 0,
    canRedo: () => s.redo.length > 0,
    dirty: () => s.rev !== s.saved,
    objects: () => clone(s.objs),
    base: () => ({ ...s.base }),
    inking: () => s.active !== null,
    native: () => ({
      s, stage: opts.stage, push: () => remember(s), full: () => full(desk), startObj: (at) => startObject(s, at),
      addPoint: (touching, at) => addPoint(s, touching, at), draw: drawObject, paint: () => paint(desk), changed: () => changed(desk),
    }),
  };
}

/** 태블릿 앱 다리는 따로 받는 묶음이라 판을 만들 때마다 찾는다. 돋보기보다 먼저 붙는다. */
function tellWatchers(ink: Ink, { opts, watches }: Desk): void {
  const bridge = ask<InkBridge>('FomsPenNative')?.made;
  for (const watch of bridge ? [bridge, ...watchers] : watchers) {
    const heard = watch(ink, opts);
    if (heard) watches.push(heard);
  }
}

export function createInk(opts: InkOptions): Ink {
  const s = emptyBoard();
  // 걸린 시간을 재려면 판이 먼저 듣고 `live` 가 나중에 들어야 한다.
  const stopPen = listenPen(opts.stage, () => desk);
  const desk: Desk = { s, opts, watches: [], live: createLive(opts.stage, s, { paint: () => paint(desk), changed: () => changed(desk) }) };
  const ink = inkOf(desk, stopPen);
  tellWatchers(ink, desk);
  return ink;
}
