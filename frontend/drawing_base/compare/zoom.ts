/** 화면 가득 견줘 보기. 두 도면이 같은 자리에서 함께 커지고 움직인다. */
import { type Html, html, NOTHING, setHtml } from '../../shell/html';

export interface Side {
  title: string;
  src: string;
}

interface Point {
  x: number;
  y: number;
}

const LARGEST = 8;
const WHEEL_STEP = 1.2;
const BUTTON_STEP = 1.4;

const box = document.createElement('div');

let sides: { old: Side | null; fresh: Side | null } = { old: null, fresh: null };
/** 한 자리에서 번갈아 보는 중인지. */
let isTurning = false;
let isFreshShown = true;
let scale = 1;
let corner: Point = { x: 0, y: 0 };
let opener: Element | null = null;

/** 그림을 누르고 있는 손가락이나 마우스. */
const fingers = new Map<number, Point>();
let spread = 0;

const pane = (): HTMLElement | null => box.querySelector('.dz-pane');

export const isOpen = (): boolean => box.isConnected;

/** 그림이 칸 밖으로 밀려나지 않게 붙들고 두 그림에 같은 자리를 준다. */
function move(): void {
  const first = pane();
  if (!first) return;
  const keep = (value: number, size: number): number => Math.min(0, Math.max(size - size * scale, value));
  corner = { x: keep(corner.x, first.clientWidth), y: keep(corner.y, first.clientHeight) };
  box.querySelectorAll<HTMLElement>('.dz-pane img').forEach(({ style }) => {
    style.transform = `translate(${corner.x}px,${corner.y}px) scale(${scale})`;
  });
}

/** 가리킨 자리를 붙든 채 키우거나 줄인다. */
function scaleBy(factor: number, at: Point): void {
  const next = Math.min(LARGEST, Math.max(1, scale * factor));
  corner = { x: at.x - (at.x - corner.x) * next / scale, y: at.y - (at.y - corner.y) * next / scale };
  scale = next;
  move();
}

function resetSize(): void {
  scale = 1;
  corner = { x: 0, y: 0 };
  move();
}

function paneHtml({ title, src }: Side, kind: 'old' | 'new'): Html {
  return html`<div class="dz-pane${kind === 'new' ? ' is-new' : ''}"><span class="dc-tag ${kind}">${title}</span><img draggable="false" src="${src}" alt="${title}"></div>`;
}

function barHtml(isPair: boolean): Html {
  const turn = html`<button type="button" data-dz="turn"><i class="fas fa-exchange-alt"></i> ${isFreshShown ? '지금 도면 보기' : '새 도면 보기'}</button>`;
  const ways = html`<button type="button" data-dz="side" class="${isTurning ? '' : 'on'}">나란히</button><button type="button" data-dz="one" class="${isTurning ? 'on' : ''}">번갈아</button>${isTurning ? turn : NOTHING}`;
  return html`<div class="dz-bar">${isPair ? ways : NOTHING}
    <button type="button" data-dz="bigger" class="dz-step" aria-label="크게">+</button><button type="button" data-dz="smaller" class="dz-step" aria-label="작게">−</button>
    <button type="button" data-dz="reset">처음 크기</button><button type="button" class="x" data-dz="close">닫기</button></div>`;
}

function draw(): void {
  const { old, fresh } = sides;
  const isPair = Boolean(old && fresh);
  const isOldShown = Boolean(old) && (!isPair || !isTurning || !isFreshShown);
  const isNewShown = Boolean(fresh) && (!isPair || !isTurning || isFreshShown);
  setHtml(box, html`${barHtml(isPair)}<div class="dz-panes${isPair && !isTurning ? '' : ' one'}">${old && isOldShown ? paneHtml(old, 'old') : NOTHING}${fresh && isNewShown ? paneHtml(fresh, 'new') : NOTHING}</div>`);
  move();
}

export function closeZoom(): void {
  fingers.clear();
  box.remove();
  if (opener instanceof HTMLElement) opener.focus();
}

function middle(): Point {
  const first = pane();
  return { x: (first?.clientWidth ?? 0) / 2, y: (first?.clientHeight ?? 0) / 2 };
}

const ACTIONS: Record<string, () => void> = {
  close: closeZoom,
  reset: resetSize,
  bigger: () => scaleBy(BUTTON_STEP, middle()),
  smaller: () => scaleBy(1 / BUTTON_STEP, middle()),
  side: () => { isTurning = false; draw(); },
  one: () => { isTurning = true; draw(); },
  turn: () => { isFreshShown = !isFreshShown; draw(); },
};

/** 다시 그리면 누른 단추가 새것으로 바뀌므로 초점을 같은 단추로 되돌린다. */
function onClick({ target }: Event): void {
  const name = target instanceof Element ? target.closest<HTMLElement>('[data-dz]')?.dataset.dz : undefined;
  if (!name) return;
  ACTIONS[name]?.();
  box.querySelector<HTMLElement>(`[data-dz="${name}"]`)?.focus();
}

function paneOf({ target }: Event): DOMRect | undefined {
  return target instanceof Element ? target.closest('.dz-pane')?.getBoundingClientRect() : undefined;
}

function onWheel(event: WheelEvent): void {
  const area = paneOf(event);
  if (!area) return;
  event.preventDefault();
  scaleBy(event.deltaY < 0 ? WHEEL_STEP : 1 / WHEEL_STEP, { x: event.clientX - area.left, y: event.clientY - area.top });
}

function onDown(event: PointerEvent): void {
  if (!paneOf(event) || !(event.target instanceof Element)) return;
  event.target.setPointerCapture(event.pointerId);
  fingers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  spread = 0;
}

function onMove(event: PointerEvent): void {
  const before = fingers.get(event.pointerId);
  if (!before) return;
  const now = { x: event.clientX, y: event.clientY };
  fingers.set(event.pointerId, now);
  const [one, two] = [...fingers.values()];
  if (!one || !two) {
    corner = { x: corner.x + now.x - before.x, y: corner.y + now.y - before.y };
    move();
    return;
  }
  const apart = Math.hypot(one.x - two.x, one.y - two.y);
  const area = paneOf(event);
  if (spread && area) scaleBy(apart / spread, { x: (one.x + two.x) / 2 - area.left, y: (one.y + two.y) / 2 - area.top });
  spread = apart;
}

function onUp({ pointerId }: PointerEvent): void {
  fingers.delete(pointerId);
  spread = 0;
}

/** 부트스트랩 창도 Escape 로 닫히므로 이 창이 떠 있는 동안에는 먼저 받아서 여기서 멈춘다. */
function onKey(event: KeyboardEvent): void {
  if (!isOpen()) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    event.stopImmediatePropagation();
    closeZoom();
  } else if (event.key === ' ' && isTurning && sides.old && sides.fresh) {
    event.preventDefault();
    ACTIONS.turn?.();
  }
}

/** 연다. 그림이 하나뿐이면 그 그림만 보인다. `host` 는 떠 있는 전달 창이다. 그 안에 붙여야 초점이 갇히지 않는다. */
export function openZoom(host: Element, old: Side | null, fresh: Side | null): void {
  opener = document.activeElement;
  sides = { old, fresh };
  isTurning = false;
  isFreshShown = true;
  scale = 1;
  corner = { x: 0, y: 0 };
  host.append(box);
  draw();
  box.querySelector<HTMLElement>('[data-dz="close"]')?.focus();
}

export function startZoom(): void {
  box.className = 'dz';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-label', '화면 가득 견줘 보기');
  box.addEventListener('click', onClick);
  box.addEventListener('wheel', onWheel, { passive: false });
  box.addEventListener('pointerdown', onDown);
  box.addEventListener('pointermove', onMove);
  box.addEventListener('pointerup', onUp);
  box.addEventListener('pointercancel', onUp);
  document.addEventListener('keydown', onKey, true);
}
