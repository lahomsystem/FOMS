/** 쓴 것만 투명한 PNG 로 뽑는다. 도면 그림은 서버가 밑에 깐다. */
import { FAMILY, arrowHead } from './ink-draw';
import { trace } from './trace';
import type { Board, InkObject, Label, Line } from './types';
import * as white from './white';

type Paper = CanvasRenderingContext2D;

/** 긴 쪽은 이보다 크게 만들지 않는다. */
const MAX_SIDE = 2956;
/** 화면에 띄우는 도면은 긴 쪽을 이만큼으로 줄여 온다. */
const SHOWN_SIDE = 1920;

function fillHead(paper: Paper, line: Line, scale: number): void {
  const [x = 0, y = 0, leftX = 0, leftY = 0, rightX = 0, rightY = 0] = arrowHead(line.points, line.strokeWidth);
  paper.fillStyle = line.stroke;
  paper.beginPath();
  paper.moveTo(x * scale, y * scale);
  paper.lineTo(leftX * scale, leftY * scale);
  paper.lineTo(rightX * scale, rightY * scale);
  paper.closePath();
  paper.fill();
}

function drawLine(paper: Paper, line: Line, scale: number): void {
  paper.strokeStyle = line.stroke;
  paper.lineWidth = line.strokeWidth * scale;
  paper.lineCap = 'round';
  paper.lineJoin = 'round';
  paper.beginPath();
  trace(line.points, scale, paper);
  paper.stroke();
  if (line.type === 'arrow') fillHead(paper, line, scale);
}

function drawLabel(paper: Paper, { fill, fontSize, text, x, y }: Label, scale: number): void {
  paper.fillStyle = fill;
  paper.font = `700 ${fontSize * scale}px ${FAMILY}`;
  paper.fillText(text, x * scale, y * scale);
}

function draw(paper: Paper, object: InkObject, scale: number): void {
  paper.save();
  paper.globalAlpha = ('opacity' in object && object.opacity) || 1;
  if (object.type === 'rect') white.fill2d(paper, object, scale);
  else if (object.type === 'text') drawLabel(paper, object, scale);
  else drawLine(paper, object, scale);
  paper.restore();
}

/** 띄운 도면이 줄인 것이면 원본은 더 클 수 있으므로, 선이 흐려지지 않게 가장 크게 그린다. */
function longSide({ w, h }: Board['natural']): number {
  const shown = Math.max(w, h);
  return shown >= SHOWN_SIDE ? MAX_SIDE : shown;
}

/** 도면 원본의 긴 쪽에 맞추고 비율은 기록 좌표를 따른다. 만들지 못하면 null 이다. */
export function toPng({ objs, base, natural }: Board): Promise<Blob | null> {
  const long = longSide(natural);
  const wide = base.w >= base.h;
  const canvas = document.createElement('canvas');
  canvas.width = wide ? long : Math.round((long * base.w) / base.h);
  canvas.height = wide ? Math.round((long * base.h) / base.w) : long;
  const paper = canvas.getContext('2d');
  if (!paper) return Promise.resolve(null);
  objs.forEach((object) => draw(paper, object, canvas.width / base.w));
  return new Promise((resolve) => {
    try {
      canvas.toBlob(resolve, 'image/png');
    } catch {
      resolve(null);
    }
  });
}
