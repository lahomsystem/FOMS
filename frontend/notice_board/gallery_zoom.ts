/**
 * 공지 사진 창에서 사진을 확대하고 옮기고 넘기는 손짓.
 *
 * - 사진을 한 번 누르면 누른 자리를 가운데 두고 2배로 커지고, 다시 누르면 돌아온다. 사진 바깥을 누르면 창을 닫는다.
 * - 두 손가락을 벌리거나 오므리면 1~4배, 커진 사진을 끌면 옮긴다. 커지지 않았을 때 옆으로 밀면 앞뒤 사진으로 넘어간다.
 * - 컴퓨터에서는 바퀴로도 키우고 줄인다.
 *
 * 브라우저가 화면을 키우는 것은 `notice_gallery.css` 의 `touch-action: none` 이 막는다.
 */
import { limitScale, PhotoView, type Point } from './photo_view';

export interface GalleryPhoto {
  stage: HTMLElement;
  img: HTMLElement;
  /** 다음 사진은 1, 앞 사진은 -1. */
  onSwipe?: (step: number) => void;
  onOutside?: () => void;
}

/** 두 손가락. 시작했을 때의 간격 · 배율 · 자리와, 무대 가운데에서 잰 두 손가락의 가운데. */
interface Pinch {
  mode: 'pinch';
  dist: number;
  base: number;
  tx: number;
  ty: number;
  mx: number;
  my: number;
}

interface OneFinger extends Point {
  mode: 'one';
  tx: number;
  ty: number;
  at: number;
  moved: boolean;
  /** 두 손가락 가운데 하나만 떼고 이어서 끄는 중이다. 떼어도 누르기나 넘기기로 치지 않는다. */
  after: boolean;
  target: EventTarget | null;
}

interface Drag extends Point {
  tx: number;
  ty: number;
  moved: boolean;
}

type Tap = (target: EventTarget | null, cx: number, cy: number) => void;

const TAP_SCALE = 2;
const SWIPE_MIN = 40;
const TAP_MS = 300;
const TAP_MOVE = 10;

function gap(a: Touch, b: Touch): number {
  return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
}

function mid(a: Touch, b: Touch): Point {
  return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 };
}

class Fingers {
  private held: Pinch | OneFinger | null = null;

  constructor(private readonly view: PhotoView, private readonly photo: GalleryPhoto, private readonly tapAt: Tap) {}

  listen(): void {
    const { stage } = this.view;
    stage.addEventListener('touchstart', (ev) => this.start(ev), { passive: true });
    stage.addEventListener('touchmove', (ev) => this.move(ev), { passive: false });
    stage.addEventListener('touchend', (ev) => this.end(ev), { passive: false });
    stage.addEventListener('touchcancel', () => {
      this.release();
      this.view.settle();
    });
  }

  private start({ touches, target }: TouchEvent): void {
    const first = touches[0];
    const second = touches[1];
    this.view.img.classList.add('is-gesture'); // 손가락을 바로 따라오게 움직임 효과를 끈다
    if (first && second) this.held = this.pinch(first, second);
    else if (first) this.held = this.oneFinger(first, target, false);
  }

  private pinch(first: Touch, second: Touch): Pinch {
    const { scale, tx, ty } = this.view;
    const center = this.view.fromCenter(mid(first, second));
    return { mode: 'pinch', dist: gap(first, second), base: scale, tx, ty, mx: center.x, my: center.y };
  }

  private oneFinger(finger: Touch, target: EventTarget | null, after: boolean): OneFinger {
    const { tx, ty } = this.view;
    return { mode: 'one', x: finger.clientX, y: finger.clientY, tx, ty, at: Date.now(), moved: false, after, target };
  }

  private move(ev: TouchEvent): void {
    const { held } = this;
    const first = ev.touches[0];
    const second = ev.touches[1];
    if (!held || !first) return;
    if (held.mode === 'pinch') {
      if (!second || !held.dist) return;
      this.spread(held, first, second);
    } else {
      if (second) return;
      this.pull(held, first);
    }
    if (ev.cancelable) ev.preventDefault();
  }

  /** 시작할 때의 값에서 매번 새로 셈하고 화면 끝에는 손을 뗄 때 맞춘다. 움직일 때마다 맞추면 사진이 가운데로 미끄러진다. */
  private spread(held: Pinch, first: Touch, second: Touch): void {
    const center = this.view.fromCenter(mid(first, second));
    const next = limitScale(held.base * gap(first, second) / held.dist);
    const ratio = next / held.base;
    this.view.moveTo(center.x - ratio * (held.mx - held.tx), center.y - ratio * (held.my - held.ty));
    this.view.scale = next;
    this.view.paint();
  }

  private pull(held: OneFinger, finger: Touch): void {
    const dx = finger.clientX - held.x;
    const dy = finger.clientY - held.y;
    if (Math.abs(dx) > TAP_MOVE || Math.abs(dy) > TAP_MOVE) held.moved = true;
    if (!this.view.isZoomed()) return;
    this.view.moveTo(held.tx + dx, held.ty + dy);
    this.view.paintInside();
  }

  private end(ev: TouchEvent): void {
    const { held } = this;
    if (!held) return;
    const left = ev.touches[0];
    const another = ev.touches[1];
    if (held.mode === 'pinch' && !another) this.view.settle();
    if (another) return;
    if (left) { this.held = this.oneFinger(left, null, true); return; }
    this.release();
    const lifted = ev.changedTouches?.[0];
    if (held.mode === 'one' && !held.after && lifted) this.lift(held, lifted, ev);
  }

  /** 한 손가락을 뗐다. 짧게 눌렀으면 누르기, 옆으로 밀었으면 넘기기다. */
  private lift(held: OneFinger, finger: Touch, ev: TouchEvent): void {
    if (!held.moved && Date.now() - held.at < TAP_MS) {
      if (ev.cancelable) ev.preventDefault(); // 뒤따르는 click 이 한 번 더 누른 것이 되지 않게 한다
      this.tapAt(held.target, finger.clientX, finger.clientY);
      return;
    }
    const dx = finger.clientX - held.x;
    const isSwipe = Math.abs(dx) >= SWIPE_MIN && Math.abs(dx) > Math.abs(finger.clientY - held.y);
    if (isSwipe && !this.view.isZoomed()) this.photo.onSwipe?.(dx < 0 ? 1 : -1);
  }

  private release(): void {
    this.held = null;
    this.view.img.classList.remove('is-gesture');
  }
}

class Mouse {
  private drag: Drag | null = null;
  /** 끌기를 끝낼 때 따라오는 click 은 누르기로 치지 않는다. */
  private skipClick = false;

  constructor(private readonly view: PhotoView, private readonly tapAt: Tap) {}

  listen(): void {
    const { stage } = this.view;
    stage.addEventListener('mousedown', (ev) => this.press(ev));
    // 끌다가 무대 밖으로 나가도 따라가게 window 에서 듣는다.
    window.addEventListener('mousemove', (ev) => this.move(ev)); // perf-ok: 사진 창은 문서마다 한 번만 만든다
    window.addEventListener('mouseup', () => this.release()); // perf-ok: 사진 창은 문서마다 한 번만 만든다
    stage.addEventListener('click', (ev) => this.click(ev));
    stage.addEventListener('wheel', (ev) => {
      ev.preventDefault();
      this.view.zoomAt(this.view.scale * (ev.deltaY > 0 ? 0.9 : 1.1), ev.clientX, ev.clientY);
    }, { passive: false });
  }

  private press(ev: MouseEvent): void {
    const { img, tx, ty } = this.view;
    this.skipClick = false;
    if (ev.button !== 0 || ev.target !== img || !this.view.isZoomed()) return;
    ev.preventDefault();
    this.drag = { x: ev.clientX, y: ev.clientY, tx, ty, moved: false };
    img.classList.add('is-gesture', 'is-dragging');
  }

  private move(ev: MouseEvent): void {
    const { drag } = this;
    if (!drag) return;
    const dx = ev.clientX - drag.x;
    const dy = ev.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
    this.view.moveTo(drag.tx + dx, drag.ty + dy);
    this.view.paintInside();
  }

  private release(): void {
    if (!this.drag) return;
    this.skipClick = this.drag.moved;
    this.drag = null;
    this.view.img.classList.remove('is-gesture', 'is-dragging');
  }

  private click(ev: MouseEvent): void {
    if (this.skipClick) { this.skipClick = false; return; }
    this.tapAt(ev.target, ev.clientX, ev.clientY);
  }
}

export interface Zoomer {
  reset: () => void;
  zoomed: () => boolean;
  zoomAt: (next: number, cx: number, cy: number) => void;
  tapAt: Tap;
}

/** 사진 창에 손짓을 단다. 다른 사진을 열거나 창을 닫을 때는 돌려준 `reset` 으로 확대를 푼다. */
export function attach(photo: GalleryPhoto): Zoomer {
  const { stage, img } = photo;
  const view = new PhotoView(stage, img);
  const tapAt: Tap = (target, cx, cy) => {
    if (view.isZoomed()) view.reset();
    else if (target === img) view.zoomAt(TAP_SCALE, cx, cy);
    else photo.onOutside?.();
  };
  new Fingers(view, photo, tapAt).listen();
  new Mouse(view, tapAt).listen();
  return {
    reset: () => view.reset(),
    zoomed: () => view.isZoomed(),
    zoomAt: (next, cx, cy) => view.zoomAt(next, cx, cy),
    tapAt,
  };
}

/** 옛 화면이 먼저 실어 둔 것이 있으면 그대로 둔다. */
export function startGalleryZoom(): void {
  const page = window as Window & { FomsNoticeGalleryZoom?: { attach: typeof attach } };
  if (!page.FomsNoticeGalleryZoom) page.FomsNoticeGalleryZoom = { attach };
}
