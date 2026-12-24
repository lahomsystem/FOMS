/**
 * 단추 옮기기. 꾹 누르면 들리고, 끌어서 놓은 자리에 남는다. 그냥 누르면 창이 열린다.
 * 누르자마자 밀면 화면이 움직인다. 마우스는 화면을 밀 일이 없어 바로 끌어도 옮겨진다.
 */
import { onSwap } from '../lib/place';
import { pointAt, put, putBeside, savedShare, saveShare, shareOf, type Point } from './spot';

const HOLD_MS = 400;
/** 이만큼 넘게 움직여야 끈 것으로 친다. */
const FAR = 8;
/** 놓은 바로 뒤에 따라오는 click 은 누른 것이 아니다. */
const AFTER_DROP_MS = 400;
/** 손가락을 뗀 뒤 브라우저가 흉내 내어 보내는 마우스 사건을 거른다. */
const AFTER_TOUCH_MS = 800;

interface Hold {
  start: Point;
  /** 단추의 왼쪽 위에서 손가락까지. */
  grip: Point;
  isMouse: boolean;
  isUp: boolean;
  spot: Point | null;
  timer: number;
}

const fingerAt = (event: TouchEvent): Point => ({ x: event.touches[0]?.clientX ?? 0, y: event.touches[0]?.clientY ?? 0 });
const mouseAt = (event: MouseEvent): Point => ({ x: event.clientX, y: event.clientY });

class Mover {
  private hold: Hold | null = null;
  private share: Point | null;
  private droppedAt = 0;
  private touchedAt = 0;

  constructor(private readonly button: HTMLElement, private readonly userId: string) {
    this.share = savedShare(userId);
  }

  /** 옮겨 둔 자리에 다시 놓는다. 숫자나 화면 크기가 바뀌어도 화면 밖으로 나가지 않는다. */
  settle(): void {
    if (this.share && !this.hold && this.button.offsetWidth) putBeside(this.button, pointAt(this.button, this.share));
  }

  private lift(): void {
    if (!this.hold) return;
    this.hold.isUp = true;
    this.button.classList.add('is-up');
    navigator.vibrate?.(15);
  }

  private press(at: Point, isMouse: boolean): void {
    const { left, top } = this.button.getBoundingClientRect();
    const timer = window.setTimeout(() => this.lift(), HOLD_MS);
    this.hold = { start: at, grip: { x: at.x - left, y: at.y - top }, isMouse, isUp: false, spot: null, timer };
  }

  private drag(at: Point, event: Event): void {
    const { hold } = this;
    if (!hold) return;
    const isFar = Math.abs(at.x - hold.start.x) + Math.abs(at.y - hold.start.y) > FAR;
    if (!hold.isUp) {
      if (!isFar) return;
      if (!hold.isMouse) {
        this.release();
        return;
      }
      window.clearTimeout(hold.timer);
      this.lift();
    }
    if (event.cancelable) event.preventDefault();
    if (isFar || hold.spot) hold.spot = put(this.button, { x: at.x - hold.grip.x, y: at.y - hold.grip.y });
  }

  /** 손을 뗀다. 옮겼으면 그 자리를 적어 두고 true 를 돌려준다. */
  private release(): boolean {
    const { hold } = this;
    if (!hold) return false;
    window.clearTimeout(hold.timer);
    this.hold = null;
    this.button.classList.remove('is-up');
    if (!hold.spot) return false;
    this.share = shareOf(this.button, putBeside(this.button, hold.spot));
    saveShare(this.userId, this.share);
    return true;
  }

  private drop(event: Event): void {
    if (!this.release()) return;
    this.droppedAt = Date.now();
    if (event.cancelable) event.preventDefault();
  }

  listen(): void {
    this.listenToFinger();
    this.listenToMouse();
    this.button.addEventListener('contextmenu', (event) => event.preventDefault());
    this.button.addEventListener('click', (event) => {
      if (Date.now() - this.droppedAt >= AFTER_DROP_MS) return;
      event.stopPropagation();
      event.preventDefault();
    }, true);
    window.addEventListener('resize', () => this.settle());
    // 옮겨 간 화면에는 + 단추가 있을 수도 있다.
    onSwap(() => window.requestAnimationFrame(() => this.settle()));
    // 숫자가 바뀌거나, 숨었다가 다시 보이거나, 글꼴이 늦게 와서 폭이 달라졌을 때.
    new ResizeObserver(() => this.settle()).observe(this.button);
  }

  private listenToFinger(): void {
    const { button } = this;
    button.addEventListener('touchstart', (event) => {
      this.touchedAt = Date.now();
      if (event.touches.length > 1) this.release();
      else this.press(fingerAt(event), false);
    }, { passive: true });
    button.addEventListener('touchmove', (event) => this.drag(fingerAt(event), event), { passive: false });
    button.addEventListener('touchend', (event) => {
      this.touchedAt = Date.now();
      this.drop(event);
    });
    button.addEventListener('touchcancel', () => this.release());
  }

  private listenToMouse(): void {
    this.button.addEventListener('mousedown', (event) => {
      if (event.button !== 0 || Date.now() - this.touchedAt <= AFTER_TOUCH_MS) return;
      this.droppedAt = 0;
      event.preventDefault();
      this.press(mouseAt(event), true);
    });
    document.addEventListener('mousemove', (event) => {
      if (this.hold?.isMouse) this.drag(mouseAt(event), event);
    });
    document.addEventListener('mouseup', (event) => {
      if (this.hold?.isMouse) this.drop(event);
    });
  }
}

export function makeMovable(button: HTMLElement, userId: string): void {
  new Mover(button, userId).listen();
}
