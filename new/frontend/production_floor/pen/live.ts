/** 쓰는 동안의 선을 캔버스에 그리고, 펜을 떼면 새로 생긴 기록만 SVG 로 붙인다. */
import { drawObject } from './ink-draw';
import { LiveCanvas } from './live-canvas';
import { closeStat, now, openStat, stat } from './live-stat';
import { LiveStroke } from './live-stroke';
import { FrameClock, timeStrokes } from './live-timing';
import type { Board, Touching } from './types';

export { statLine } from './live-stat';
export { trace } from './trace';

interface Around {
  paint: () => void;
  changed: () => void;
}

export interface Live {
  /** 캔버스를 맨 위에 둔다. */
  place: () => void;
  begin: (touching: Touching) => void;
  move: (touching: Touching, event: PointerEvent) => void;
  end: (touching: Touching) => void;
  destroy: () => void;
}

class LiveInk implements Live {
  private readonly layer: LiveCanvas;
  private readonly frames = new FrameClock();
  private readonly stopTiming: () => void;
  private stroke: LiveStroke | null = null;

  constructor(stage: HTMLElement, private readonly s: Board, private readonly around: Around) {
    this.layer = new LiveCanvas(stage);
    this.stopTiming = timeStrokes(stage, s, { canvas: () => this.layer.canvas, writing: () => this.stroke !== null });
  }

  place(): void {
    this.layer.place();
  }

  /** 새 기록을 목록에 넣은 바로 뒤에 부른다. */
  begin(touching: Touching): void {
    const line = touching.obj;
    const start = now();
    const box = this.layer.fit(this.layer.place());
    const { front, spare } = this.layer;
    touching.from = this.s.objs.length - 1;
    touching.first = line;
    if (!front || !this.s.svg || !line || line.type === 'rect') return;
    this.stroke = new LiveStroke(line, front, spare, this.s, this.s.svg, box);
    this.layer.show(String(line.opacity || 1));
    this.stroke.start();
    openStat(start);
    this.frames.start();
  }

  move(touching: Touching, event: PointerEvent): void {
    if (touching.obj && touching.obj.type !== 'rect') this.stroke?.follow(touching.obj, event);
  }

  /** 캔버스는 숨기기만 하고 다음에 닿을 때 지운다. 바로 지우면 SVG 가 뜨기 전에 선이 깜빡인다. */
  end(touching: Touching): void {
    closeStat();
    this.frames.stop();
    if (this.stroke) this.layer.show('0');
    this.stroke = null;
    if (this.append(touching)) this.around.changed();
    else this.around.paint();
    if (stat.predicted > 0) this.layer.makeSpare();
  }

  destroy(): void {
    this.stopTiming();
    this.stroke = null;
    stat.current = null;
    this.frames.stop();
    this.layer.remove();
  }

  /** 앞에 그린 것이 그대로일 때만 새 기록을 붙인다. 아니면 false 를 주어 모두 다시 그리게 한다. */
  private append({ first, from = 0 }: Touching): boolean {
    const { objs, svg } = this.s;
    if (!first || objs[from] !== first || svg?.children.length !== from) return false;
    objs.slice(from).forEach((object, index) => { this.s.lastG = svg.appendChild(drawObject(object, from + index)); });
    return true;
  }
}

export const createLive = (stage: HTMLElement, s: Board, around: Around): Live => new LiveInk(stage, s, around);
