/**
 * 창을 아래로 쓸어내려 닫기. 창 머리는 어디를 잡아도 되고, 목록은 맨 위에 있을 때만 된다.
 * 조금 내리다 놓으면 제자리로 돌아간다.
 */
import type { Point } from './spot';
import { uiZoom } from './zoom';

/** 이만큼 움직여야 어느 쪽으로 미는지 안다. 그 전에는 그냥 누른 것일 수 있다. */
const FAR = 6;
/** 이만큼 내리고 놓으면 닫는다. */
const CLOSE_AT = 120;
/** 짧게 내려도 이 빠르기(1ms 에 움직인 px)로 튕기면 닫는다. */
const FLICK = 0.5;
const FLICK_AT = 30;
/** 창이 화면 밖으로 내려가는 시간. phone.css 의 .is-leaving 과 같다. */
const LEAVE_MS = 200;

const fingerOf = (event: TouchEvent): Point => ({ x: event.touches[0]?.clientX ?? 0, y: event.touches[0]?.clientY ?? 0 });

/** 손가락 하나가 닿아서 떨어질 때까지. */
class Pull {
  private letGo: () => void = () => undefined;
  private isPulling = false;
  private last: { y: number; at: number };
  private speed = 0;

  constructor(private readonly panel: HTMLElement, private readonly from: Point, at: number, private readonly onClose: () => void) {
    this.last = { y: from.y, at };
  }

  /** 목록이 다시 그려져 손 밑의 줄이 없어져도 끝까지 따라가게, 처음 닿은 것에 건다. */
  follow(target: EventTarget): void {
    const move = (event: Event) => this.move(event as TouchEvent);
    const drop = () => this.drop();
    const goBack = () => this.goBack();
    target.addEventListener('touchmove', move, { passive: false });
    target.addEventListener('touchend', drop);
    target.addEventListener('touchcancel', goBack);
    this.letGo = () => {
      target.removeEventListener('touchmove', move);
      target.removeEventListener('touchend', drop);
      target.removeEventListener('touchcancel', goBack);
    };
  }

  private move(event: TouchEvent): void {
    if (event.touches.length > 1) {
      this.goBack();
      return;
    }
    const { x, y } = fingerOf(event);
    const down = y - this.from.y;
    const aside = Math.abs(x - this.from.x);
    if (!this.isPulling) {
      if (Math.max(Math.abs(down), aside) < FAR) return;
      if (down <= aside) {
        this.letGo();
        return;
      }
      this.isPulling = true;
      this.panel.classList.add('is-pulled');
    }
    if (event.cancelable) event.preventDefault();
    this.speed = (y - this.last.y) / Math.max(1, event.timeStamp - this.last.at);
    this.last = { y, at: event.timeStamp };
    this.panel.style.setProperty('--mytask-pull', `${Math.max(0, down) / uiZoom()}px`);
  }

  private drop(): void {
    const down = this.last.y - this.from.y;
    const isEnough = down >= CLOSE_AT || (down >= FLICK_AT && this.speed >= FLICK);
    if (!this.isPulling || !isEnough) {
      this.goBack();
      return;
    }
    this.letGo();
    this.panel.classList.add('is-leaving');
    window.setTimeout(() => {
      // 내려가는 사이에 뒤로 가기로 먼저 닫혔을 수 있다.
      if (this.panel.isConnected) this.onClose();
    }, LEAVE_MS);
  }

  private goBack(): void {
    this.letGo();
    this.panel.classList.remove('is-pulled');
    this.panel.style.removeProperty('--mytask-pull');
  }
}

export function closeByPull(panel: HTMLElement, list: HTMLElement, onClose: () => void): void {
  panel.addEventListener('touchstart', (event) => {
    const { target } = event;
    if (!(target instanceof Element) || event.touches.length > 1 || panel.classList.contains('is-leaving')) return;
    if (list.contains(target) && list.scrollTop > 0) return;
    new Pull(panel, fingerOf(event), event.timeStamp, onClose).follow(target);
  }, { passive: true });
}
