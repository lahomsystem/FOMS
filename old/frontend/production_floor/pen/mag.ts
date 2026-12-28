/** 돋보기 쓰기 칸. 도면의 한 자리를 오른쪽 칸에 크게 보이고, 거기에 크게 쓴 것을 도면에 작게 남긴다. */
import { offer } from '../../shell/hub';
import { zoom } from '../lib/links';
import { onInkMade } from './ink';
import { svgNode, tenth } from './ink-draw';
import { dragFrame, holdFinger } from './mag-drag';
import { type Magnifier, type Seen, follow, isLocked, layout, makeOver, moveFrame, paintPad, placeFrame } from './mag-view';
import { padDown, padMove, padUp, thin } from './mag-write';
import type { Ink, InkOptions, InkWatch } from './types';

/** 켤 때마다 이 배율로 연다. 고른 배율은 기기에 남기지 않는다. */
const ZOOM = 3;
/** [다음 칸]을 누르면 틀 너비의 이만큼 오른쪽으로 간다. */
const NEXT_STEP = 0.8;

/** 지금 쓰는 판의 돋보기. */
let current: Magnifier | null = null;
/** 누르기를 이미 듣고 있는 크게 보기 창. */
const heard = new WeakSet<HTMLElement>();

/** 켜져 있는 동안 창 크기 · 확대 · 잠금이 바뀌는지 프레임마다 보고, 바뀐 것만 고친다. */
function watch(mag: Magnifier): void {
  mag.tick = 0;
  if (!mag.on) return;
  const { viewer, paper } = mag;
  const sizes = [viewer.clientWidth, viewer.clientHeight, paper.clientWidth, paper.clientHeight].join(',');
  if (sizes !== mag.sizes) {
    mag.sizes = sizes;
    layout(mag);
  }
  follow(mag);
  lockButtons(mag);
  mag.tick = requestAnimationFrame(() => watch(mag));
}

function lockButtons(mag: Magnifier): void {
  const locked = isLocked(mag);
  if (locked === mag.locked) return;
  mag.locked = locked;
  mag.panel.querySelectorAll('button').forEach((button) => { button.disabled = locked; });
}

function setZoom(mag: Magnifier, times: number): void {
  mag.zoom = times;
  mag.panel.querySelectorAll('[data-pp-mag-zoom]').forEach((button) => {
    button.setAttribute('aria-pressed', String(Number(button.getAttribute('data-pp-mag-zoom')) === times));
  });
}

function turn(mag: Magnifier, on: boolean): void {
  if (on && isLocked(mag)) return;
  mag.on = on;
  mag.panel.hidden = !on;
  mag.toggle.setAttribute('aria-pressed', String(on));
  mag.viewer.classList.toggle('is-mag', on);
  if (on) {
    setZoom(mag, ZOOM);
    mag.over ??= makeOver(mag);
    mag.inside.stage.appendChild(mag.over.layer);
  } else {
    mag.over?.layer.remove();
    mag.copies.textContent = '';
  }
  // 칸이 열리고 닫히면 도면이 놓이는 자리의 크기가 바뀐다.
  zoom()?.refit();
  mag.ink.fit();
  mag.sizes = '';
  mag.locked = null;
  if (on) show(mag);
  mag.onChange?.();
}

function show(mag: Magnifier): void {
  layout(mag);
  if (!mag.placed) placeFrame(mag);
  paintPad(mag);
  follow(mag);
  if (!mag.tick) watch(mag);
}

const BUTTONS: [selector: string, press: (mag: Magnifier, button: Element) => void][] = [
  ['[data-pp-mag-zoom]', (mag, button) => {
    setZoom(mag, Number(button.getAttribute('data-pp-mag-zoom')));
    layout(mag);
  }],
  ['[data-pp-mag-next]', (mag) => moveFrame(mag, mag.frame.x + mag.frame.w * NEXT_STEP, mag.frame.y)],
  ['[data-pp-mag-line]', (mag) => moveFrame(mag, mag.lineX, mag.frame.y + mag.frame.h)],
];

function onClick({ target }: Event): void {
  const mag = current;
  if (!mag || !(target instanceof Element) || target.closest('[data-pp-viewer]') !== mag.viewer) return;
  if (target.closest('[data-pp-mag-toggle]')) {
    turn(mag, !mag.on);
    return;
  }
  if (!mag.on || isLocked(mag) || mag.drag) return;
  for (const [selector, press] of BUTTONS) {
    const button = target.closest(selector);
    if (!button) continue;
    press(mag, button);
    mag.onChange?.();
    return;
  }
}

/** 화면을 열 때마다 꺼진 채로 만든다. 돋보기 칸이 없는 화면이면 null 을 준다. */
function make(ink: Ink, { img, onChange }: InkOptions): Magnifier | null {
  const inside = ink.native();
  const viewer = inside.stage.closest<HTMLElement>('[data-pp-viewer]');
  const panel = viewer?.querySelector<HTMLElement>('[data-pp-mag]');
  const toggle = viewer?.querySelector('[data-pp-mag-toggle]');
  const paper = panel?.querySelector<SVGSVGElement>('[data-pp-mag-svg]');
  const box = panel?.querySelector<HTMLElement>('[data-pp-mag-box]');
  if (!viewer || !panel || !toggle || !paper || !box) return null;
  panel.hidden = true;
  toggle.setAttribute('aria-pressed', 'false');
  paper.textContent = '';
  return {
    ink, inside, s: inside.s, img, onChange, viewer, panel, toggle, box, paper,
    picture: paper.appendChild(svgNode('image', { x: 0, y: 0, width: 1, height: 1, preserveAspectRatio: 'none' })),
    copies: paper.appendChild(svgNode('g', {})),
    wet: paper.appendChild(svgNode('path', { class: 'pp-mag-wet', d: '' })),
    wetShape: null, over: null, on: false, zoom: ZOOM, frame: { x: 0, y: 0, w: 0, h: 0 }, lineX: 0, placed: false,
    drag: null, holdsFinger: false, forwarding: false, passing: null, touching: null, tick: 0, sizes: '', locked: null, seen: null,
  };
}

/** 돌려주는 함수를 부르면 그만 듣는다. */
function listen(mag: Magnifier): () => void {
  const { box, inside: { stage } } = mag;
  const drag = (event: PointerEvent): void => dragFrame(mag, event);
  const hold = (event: TouchEvent): void => holdFinger(mag, event);
  const down = (event: PointerEvent): void => padDown(mag, event);
  const move = (event: PointerEvent): void => padMove(mag, event);
  const up = (event: PointerEvent): void => padUp(mag, event);
  const onStage = ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'lostpointercapture'] as const;
  const fingers = ['touchstart', 'touchmove', 'touchend', 'touchcancel'] as const;
  const onPad = [['pointerdown', down], ['pointermove', move], ['pointerup', up], ['pointercancel', up], ['lostpointercapture', up]] as const;
  onStage.forEach((type) => stage.addEventListener(type, drag, true));
  fingers.forEach((type) => stage.addEventListener(type, hold, { capture: true, passive: false }));
  onPad.forEach(([type, listener]) => box.addEventListener(type, listener));
  return () => {
    onStage.forEach((type) => stage.removeEventListener(type, drag, true));
    fingers.forEach((type) => stage.removeEventListener(type, hold, true));
    onPad.forEach(([type, listener]) => box.removeEventListener(type, listener));
  };
}

function attach(ink: Ink, opts: InkOptions): InkWatch | void {
  const mag = make(ink, opts);
  if (!mag) return undefined;
  const stop = listen(mag);
  if (!heard.has(mag.viewer)) mag.viewer.addEventListener('click', onClick);
  heard.add(mag.viewer);
  current = mag;
  return {
    changed: () => paintPad(mag),
    closing: () => {
      if (mag.on) turn(mag, false);
      mag.viewer.classList.remove('is-mag');
      cancelAnimationFrame(mag.tick);
      stop();
      mag.paper.textContent = '';
      if (current === mag) current = null;
    },
  };
}

/** 지금 칸이 화면의 어디에서 도면의 어디를 보이는지. 틀을 끄는 동안에는 놓을 때까지 앞의 것을 준다. */
function view(): Seen | null {
  const mag = current;
  if (!mag?.on || !mag.s.svg) return null;
  if (mag.drag && mag.seen) return mag.seen;
  const { left, top, width, height } = mag.paper.getBoundingClientRect();
  const { x, y, w, h } = mag.frame;
  mag.seen = {
    rect: { x: tenth(left), y: tenth(top), w: tenth(width), h: tenth(height) }, fx: tenth(x), fy: tenth(y), fw: tenth(w), fh: tenth(h), zoom: mag.zoom,
  };
  return mag.seen;
}

/** 태블릿 앱 다리가 쓰는 것. 앱이 받은 펜 사건을 칸에서 일어난 것처럼 넣어 준다. */
export interface PenMag {
  view: () => Seen | null;
  width: (chosen: number) => number;
  feed: (type: string, init: PointerEventInit) => void;
}

/** 문서에 한 번만 부른다. */
export function startMag(): void {
  onInkMade(attach);
  offer<PenMag>('FomsPenMag', {
    view,
    width: (chosen) => (current ? thin(current, chosen) : chosen),
    feed: (type, init) => { if (current?.on) current.box.dispatchEvent(new PointerEvent(type, init)); },
  });
}
