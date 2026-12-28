/** 펜 사건을 처리하는 데 걸린 시간을 잰다. 판이 듣는 것보다 먼저 한 번, 나중에 한 번 듣는다. */
import { now, stat } from './live-stat';
import * as touch from './touch';
import type { Board } from './types';

/** 프레임 사이가 이보다 길면 한 프레임 넘게 놓친 것이다. */
const LONG_FRAME = 33.4;

interface Watched {
  canvas: () => HTMLCanvasElement | null;
  writing: () => boolean;
}

/** 쓰는 동안만 프레임 사이를 잰다. */
export class FrameClock {
  private request = 0;
  private before = 0;

  start(): void {
    this.before = 0;
    if (!this.request) this.request = requestAnimationFrame(this.tick);
  }

  stop(): void {
    if (this.request) cancelAnimationFrame(this.request);
    this.request = 0;
  }

  private readonly tick = (at: number): void => {
    this.request = 0;
    if (!stat.current) return;
    if (this.before && at - this.before > LONG_FRAME) stat.current.long += 1;
    this.before = at;
    this.request = requestAnimationFrame(this.tick);
  };
}

function count(event: PointerEvent, began: number): void {
  const stroke = stat.current;
  if (!stroke) return;
  const joined = typeof event.getCoalescedEvents === 'function' ? event.getCoalescedEvents() : [];
  const took = now() - began;
  stroke.n += 1;
  stroke.at = now();
  stroke.sum += took;
  stroke.max = Math.max(stroke.max, took);
  stroke.pts += joined.length || 1;
  stroke.wait += Math.max(0, began - (joined[0] ? joined[0].timeStamp : event.timeStamp || began));
}

/** 돌려주는 함수를 부르면 그만 듣는다. */
export function timeStrokes(stage: HTMLElement, s: Board, { canvas, writing }: Watched): () => void {
  let downAt = 0;
  let moveAt = 0;
  // 지우개일 때는 캔버스를 눌림에서 빼야 아래에 있는 선이 잡힌다.
  const catches = (value: '' | 'none'): void => {
    const top = canvas();
    if (top) top.style.pointerEvents = value;
  };
  const beforeDown = (event: PointerEvent): void => {
    downAt = now();
    catches(s.tool === 'erase' || touch.rub(event) ? 'none' : '');
  };
  const afterDown = (): void => {
    if (stat.current && stat.current.start >= downAt) stat.current.down = now() - downAt;
  };
  const beforeMove = (event: PointerEvent): void => {
    if (canvas() && touch.rub(event)) catches('none');
    moveAt = s.active?.id === event.pointerId && writing() ? now() : 0;
  };
  const afterMove = (event: PointerEvent): void => {
    if (!moveAt) return;
    count(event, moveAt);
    moveAt = 0;
  };
  const lifted = (): void => catches('');
  const heard = [
    ['pointerdown', beforeDown, true], ['pointerdown', afterDown, false], ['pointermove', beforeMove, true], ['pointermove', afterMove, false],
    ['pointerup', lifted, false], ['pointercancel', lifted, false],
  ] as const;
  heard.forEach(([type, listener, first]) => stage.addEventListener(type, listener, first));
  return () => heard.forEach(([type, listener, first]) => stage.removeEventListener(type, listener, first));
}
