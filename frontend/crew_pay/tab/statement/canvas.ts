/** 명세서 한 장을 화면 밖의 그림판에 그린다. 기사님 폰의 명세서와 같은 모양이고, 줄이 많으면 세로로 늘어난다. */

import { make } from '../dom';
import { COLORS, painterOn } from './painter';
import type { Painter, TextLook } from './painter';
import type { DaySheet, Row, Sheet } from './sheet';

const WIDTH = 390;
/** 폰에서 키워 봐도 흐리지 않게 세 배로 그린다. */
const SCALE = 3;
/** 브라우저가 그릴 수 있는 한 변의 끝(약 32,767)보다 조금 작게 잡는다. */
const MAX_SIDE = 32000;
/** 높이를 모르는 채 바탕을 칠할 때 쓰는 넉넉한 높이. */
const TALL = 100000;

const HEAD_HEIGHT = 78;
const LEFT = 14;
const RIGHT = WIDTH - 14;
/** 카드 안쪽의 왼쪽과 오른쪽 끝. */
const INNER_LEFT = LEFT + 16;
const INNER_RIGHT = RIGHT - 16;
/** 날짜 카드의 글이 시작하는 자리. */
const ROW_LEFT = LEFT + 14;
const ROW_WIDTH = INNER_RIGHT - 2 - INNER_LEFT;
const DAY_HEAD_HEIGHT = 60;

const META: TextLook = { size: 14, weight: 400, color: COLORS.softText };
const STRONG: TextLook = { size: 16, weight: 800, color: COLORS.text };
const ROW_NAME: TextLook = { size: 15, weight: 700, color: COLORS.text };
const NOTE: TextLook = { size: 14, weight: 400, color: COLORS.warnText };

const toRight = (look: TextLook): TextLook => ({ ...look, isRight: true });

function paintHead(pen: Painter, sheet: Sheet): void {
  pen.rect(0, 0, WIDTH, HEAD_HEIGHT, COLORS.brand);
  pen.faded(0.9, () => { pen.text(sheet.head, 18, 25, { size: 14, weight: 400, color: COLORS.onBrand }); });
  if (sheet.open) pen.chip('마감 전', WIDTH - 18, 25, 'warn', true);
  pen.text(sheet.title, 18, 52, { size: 20, weight: 800, color: COLORS.onBrand });
}

/** 합계 카드의 높이. 상자를 글보다 먼저 그려야 해서 미리 센다. */
function sumsHeight({ marks, sums, taxes }: Sheet, noteLines: number): number {
  const note = noteLines ? 6 + noteLines * 20 : 0;
  return 14 + (marks.length ? 32 : 0) + sums.length * 32 + 9 + 32 + taxes.length * 30 + 8 + 46 + note + 12;
}

function paintMarks(pen: Painter, marks: readonly string[], y: number): number {
  let x = INNER_LEFT;
  for (const mark of marks) x += pen.chip(mark, x, y + 12, 'ok') + 6;
  return marks.length ? y + 32 : y;
}

/** 시공비부터 받을 금액까지. 다 그린 자리의 높이를 돌려준다. */
function paintAmounts(pen: Painter, sheet: Sheet, top: number): number {
  let y = top;
  for (const { name, amount } of sheet.sums) {
    pen.text(name, INNER_LEFT, y + 16, { size: 16, weight: 400, color: COLORS.text });
    pen.text(amount, INNER_RIGHT, y + 16, toRight({ size: 16, weight: 700, color: COLORS.text }));
    y += 32;
  }
  pen.rect(INNER_LEFT, y + 4, INNER_RIGHT - INNER_LEFT, 1, COLORS.line);
  y += 9;
  pen.text('합계', INNER_LEFT, y + 16, STRONG);
  pen.text(sheet.total, INNER_RIGHT, y + 16, toRight({ size: 16, weight: 700, color: COLORS.text }));
  y += 32;
  for (const { name, amount } of sheet.taxes) {
    pen.text(name, INNER_LEFT, y + 15, { size: 15, weight: 400, color: COLORS.softText });
    pen.text(amount, INNER_RIGHT, y + 15, toRight({ size: 15, weight: 700, color: COLORS.softText }));
    y += 30;
  }
  pen.rect(INNER_LEFT, y + 6, INNER_RIGHT - INNER_LEFT, 2, COLORS.strongLine);
  y += 8;
  pen.text(sheet.netLabel, INNER_LEFT, y + 25, { size: 17, weight: 800, color: COLORS.text });
  pen.text(sheet.net, INNER_RIGHT, y + 23, toRight({ size: 26, weight: 800, color: COLORS.brand }));
  return y + 46;
}

/** 합계 카드를 그리고 카드 아래쪽 끝을 돌려준다. */
function paintSums(pen: Painter, sheet: Sheet, top: number): number {
  const note = sheet.note ? pen.wrap(sheet.note, INNER_RIGHT - INNER_LEFT, NOTE) : [];
  const height = sumsHeight(sheet, note.length);
  pen.box({ x: LEFT + 0.5, y: top + 0.5, width: RIGHT - LEFT - 1, height: height - 1, radius: 14 }, COLORS.card, COLORS.line);
  const noteTop = paintAmounts(pen, sheet, paintMarks(pen, sheet.marks, top + 14)) + 6;
  note.forEach((line, index) => { pen.text(line, INNER_LEFT, noteTop + index * 20 + 10, NOTE); });
  return top + height;
}

/** 너비에 맞춰 줄을 나눈 한 줄. */
interface WrappedRow {
  amount: string;
  names: string[];
  metas: string[];
  height: number;
}

function wrapRow(pen: Painter, { name, meta, amount }: Row): WrappedRow {
  const names = pen.wrap(name, ROW_WIDTH - pen.width(amount, ROW_NAME) - 12, ROW_NAME);
  const metas = meta ? pen.wrap(meta, ROW_WIDTH, META) : [];
  return { amount, names, metas, height: 16 + names.length * 21 + metas.length * 19 };
}

function paintRow(pen: Painter, { amount, names, metas }: WrappedRow, top: number): void {
  let y = top + 8;
  pen.text(amount, INNER_RIGHT, y + 10, toRight(ROW_NAME));
  for (const name of names) {
    pen.text(name, ROW_LEFT, y + 10, ROW_NAME);
    y += 21;
  }
  for (const meta of metas) {
    pen.text(meta, ROW_LEFT, y + 11, META);
    y += 19;
  }
}

function paintDayHead(pen: Painter, { label, meta, amount }: DaySheet, top: number): void {
  pen.text('▾', ROW_LEFT, top + 30, { size: 12, weight: 400, color: COLORS.softText });
  pen.text(label, LEFT + 34, top + 20, STRONG);
  if (meta) pen.text(meta, LEFT + 34, top + 42, META);
  pen.text(amount, INNER_RIGHT, top + 30, toRight(STRONG));
  pen.rect(LEFT + 1, top + DAY_HEAD_HEIGHT, RIGHT - LEFT - 2, 1, COLORS.rowLine);
}

/** 하루 카드를 그리고 카드 아래쪽 끝을 돌려준다. */
function paintDay(pen: Painter, day: DaySheet, top: number): number {
  const rows = day.rows.map((row) => wrapRow(pen, row));
  const height = DAY_HEAD_HEIGHT + 1 + 4 + rows.reduce((sum, row) => sum + row.height, 0) + 12;
  pen.box({ x: LEFT + 0.5, y: top + 0.5, width: RIGHT - LEFT - 1, height: height - 1, radius: 12 }, COLORS.card, COLORS.line);
  paintDayHead(pen, day, top);
  let y = top + DAY_HEAD_HEIGHT + 1 + 4;
  rows.forEach((row, index) => {
    if (index) pen.rect(ROW_LEFT, y, RIGHT - 14 - ROW_LEFT, 1, COLORS.rowLine);
    paintRow(pen, row, y);
    y += row.height;
  });
  return top + height;
}

function paintDays(pen: Painter, { days, dayMeta }: Sheet, top: number): number {
  const titleWidth = pen.text('날짜별 내역', LEFT + 4, top + 12, STRONG);
  pen.text(` · ${dayMeta}`, LEFT + 4 + titleWidth, top + 13, META);
  let y = top + 32;
  if (!days.length) {
    pen.text('이 달에는 내역이 없습니다.', LEFT + 4, y + 12, { size: 15, weight: 400, color: COLORS.softText });
    y += 32;
  }
  for (const day of days) y = paintDay(pen, day, y) + 8;
  return y;
}

/** 한 장을 그리고 그 높이를 돌려준다. */
function paint(canvas: CanvasRenderingContext2D, sheet: Sheet, family: string): number {
  const pen = painterOn(canvas, family);
  pen.rect(0, 0, WIDTH, TALL, COLORS.back);
  paintHead(pen, sheet);
  const sumsBottom = paintSums(pen, sheet, HEAD_HEIGHT + 14);
  return Math.ceil(paintDays(pen, sheet, sumsBottom + 12) + 20);
}

function boardOf(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const board = make('canvas');
  board.width = width;
  board.height = height;
  const context = board.getContext('2d');
  if (!context) throw new Error('그림을 만들지 못했습니다.');
  return [board, context];
}

/** 작은 그림판에 한 번 그려 높이를 재고, 그 높이의 그림판에 다시 그린다. */
export function drawStatement(sheet: Sheet, family: string): HTMLCanvasElement {
  const height = paint(boardOf(1, 1)[1], sheet, family);
  const scale = Math.min(SCALE, MAX_SIDE / height);
  const [board, context] = boardOf(Math.round(WIDTH * scale), Math.round(height * scale));
  context.scale(scale, scale);
  paint(context, sheet, family);
  return board;
}
