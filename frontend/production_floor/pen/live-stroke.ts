/** 지금 쓰는 선 하나를 캔버스에 덧그린다. 펜 사건마다 새 조각만 그려 늦지 않게 한다. */
import { arrowHead } from './ink-draw';
import type { Paper, Sheet } from './live-canvas';
import { stat } from './live-stat';
import { curve, middle, onCanvas, pointOf } from './trace';
import type { Board, Line, Point } from './types';

/** 예측 점은 한 프레임 안쪽의 것만 쓴다. */
const ONE_FRAME = 17;

type Area = [x: number, y: number, width: number, height: number];

/** 캔버스가 화면에 보이는 자리와, 화면 1px 이 캔버스에서 몇 px 인지. */
interface Frame {
  box: DOMRect;
  ratio: number;
}

/** 기록 좌표를 캔버스 좌표로 옮기는 값. */
interface Scale {
  x: number;
  y: number;
  left: number;
  top: number;
}

function scaleOf(s: Board, svg: SVGSVGElement, { box, ratio }: Frame): Scale {
  const shown = svg.getBoundingClientRect();
  return { x: (shown.width / s.base.w) * ratio, y: (shown.height / s.base.h) * ratio, left: (shown.left - box.left) * ratio, top: (shown.top - box.top) * ratio };
}

function polyline(paper: Paper, points: Point[]): void {
  paper.beginPath();
  points.forEach(([x, y], index) => { if (index) paper.lineTo(x, y); else paper.moveTo(x, y); });
}

function guessed(event: PointerEvent): PointerEvent | undefined {
  const list = typeof event.getPredictedEvents === 'function' ? event.getPredictedEvents() : [];
  if (list.length) stat.predicted = 1;
  let best = list[0];
  for (const next of list.slice(1)) if (event.timeStamp && next.timeStamp - event.timeStamp <= ONE_FRAME) best = next;
  return best;
}

export class LiveStroke {
  /** 다음에 그릴 조각의 번호. */
  private done = 1;
  /** 예측 점으로 그은 자리. 다음 사건에 지운다. */
  private tail: Area | null = null;
  private readonly scale: Scale;
  private readonly width: number;
  private readonly frame: Frame;

  constructor(private line: Line, private readonly front: Sheet, private readonly spare: Sheet | null, s: Board, svg: SVGSVGElement, box: DOMRect) {
    this.frame = { box, ratio: front.canvas.width / (box.width || 1) };
    this.scale = scaleOf(s, svg, this.frame);
    this.width = line.strokeWidth * this.scale.x;
    if (line.type !== 'pen') this.spare = null;
    this.ready(front.paper);
    if (this.spare) this.ready(this.spare.paper);
  }

  start(): void {
    if (this.line.type === 'arrow') this.arrow();
    else this.both(1, false);
  }

  /** 점이 늘지 않았어도 부른다. 그래야 꺾는 자리에 예측한 선이 남지 않는다. */
  follow(line: Line, event: PointerEvent): void {
    if (line.type === 'arrow') { this.arrow(); return; }
    this.dropTail();
    if (line !== this.line) {
      this.both(this.done, true);
      this.line = line;
      this.done = 1;
    }
    const last = (line.points.length >> 1) - 1;
    if (last > this.done) {
      this.both(this.done, false);
      this.done = last;
    }
    this.guess(event);
  }

  private ready(paper: Paper): void {
    paper.clearRect(0, 0, this.front.canvas.width, this.front.canvas.height);
    paper.lineCap = 'round';
    paper.lineJoin = 'round';
    paper.strokeStyle = this.line.stroke;
    paper.fillStyle = this.line.stroke;
    paper.lineWidth = this.width;
  }

  private at(index: number, points = this.line.points): Point {
    const [x, y] = pointOf(points, index);
    return [this.scale.left + x * this.scale.x, this.scale.top + y * this.scale.y];
  }

  private both(from: number, toEnd: boolean): void {
    this.part(this.front.paper, from, toEnd);
    if (this.spare) this.part(this.spare.paper, from, toEnd);
  }

  private part(paper: Paper, from: number, toEnd: boolean): void {
    const count = this.line.points.length >> 1;
    paper.beginPath();
    curve(count, (index) => this.at(index), from, toEnd, onCanvas(paper));
    if (count < 2) {
      const [x, y] = this.at(0);
      paper.lineTo(x + 0.01, y);
    }
    paper.stroke();
  }

  /** 화살표는 짧아서 통째로 다시 그린다. */
  private arrow(): void {
    const { canvas, paper } = this.front;
    paper.clearRect(0, 0, canvas.width, canvas.height);
    this.part(paper, 1, true);
    const head = arrowHead(this.line.points, this.line.strokeWidth);
    polyline(paper, [0, 1, 2].map((index) => this.at(index, head)));
    paper.closePath();
    paper.fill();
  }

  private dropTail(): void {
    if (!this.tail || !this.spare) return;
    const [x, y, width, height] = this.tail;
    this.tail = null;
    this.front.paper.clearRect(x, y, width, height);
    this.front.paper.drawImage(this.spare.canvas, x, y, width, height, x, y, width, height);
  }

  /** 곧 닿을 자리까지 미리 긋는다. 화면에만 그리고 기록에는 넣지 않는다. */
  private guess(event: PointerEvent): void {
    const next = guessed(event);
    if (!this.spare) return;
    const last = (this.line.points.length >> 1) - 1;
    const points = [this.done > 1 ? middle(this.at(this.done - 1), this.at(this.done)) : this.at(0), this.at(last)];
    const { box, ratio } = this.frame;
    if (next) points.push([(next.clientX - box.left) * ratio, (next.clientY - box.top) * ratio]);
    polyline(this.front.paper, points);
    this.front.paper.stroke();
    this.tail = this.around(points);
  }

  private around(points: Point[]): Area {
    const { width, height } = this.front.canvas;
    const pad = this.width / 2 + 2;
    const xs = points.map(([x]) => x);
    const ys = points.map(([, y]) => y);
    const left = Math.max(0, Math.floor(Math.min(...xs) - pad));
    const top = Math.max(0, Math.floor(Math.min(...ys) - pad));
    const right = Math.min(width, Math.ceil(Math.max(...xs) + pad));
    const bottom = Math.min(height, Math.ceil(Math.max(...ys) + pad));
    return [left, top, Math.max(1, right - left), Math.max(1, bottom - top)];
  }
}
