/** 결제한 금액에서 하나씩 더하고 빼 정산 금액에 이르는 차트. 앞 단계가 끝난 높이에서 다음 단계가 시작한다. */

import { roundTopBar } from '../lib/chart';
import { fill, makeSvg } from '../lib/dom';
import { formatTick, toMan } from '../lib/money';
import { chartHeight, chartSvg, label, makeFrame } from './chart-frame';
import type { Frame } from './chart-frame';
import { DOWN_COLOR, TOTAL_COLOR, UP_COLOR } from './colors';
import { signedWonText, wonText } from './text';
import type { Tip, TipLine } from './tooltip';

export interface FlowStep {
  label: string;
  amount: number;
  /** 마지막 합계 막대. 0 에서 시작한다. */
  total: boolean;
  note?: string | undefined;
}

interface Block extends FlowStep {
  from: number;
  to: number;
}

// 아래쪽은 단계 이름이 두 줄까지 들어간다.
const EDGE = { top: 24, right: 10, bottom: 56, left: 56 };

/** 단계마다 막대가 시작하고 끝나는 금액. */
function blocksOf(steps: readonly FlowStep[]): Block[] {
  let running = 0;
  return steps.map((step) => {
    if (step.total) return { ...step, from: 0, to: step.amount };
    const from = running;
    running += step.amount;
    return { ...step, from, to: running };
  });
}

/** 이름을 한 줄이나 두 줄로 나눈다. "지급 보류·한도" 는 가운뎃점에서, "결제 정산액" 은 빈칸에서 나뉜다. */
function nameLines(name: string): string[] {
  const text = name.trim();
  const dot = text.indexOf('·');
  const at = dot < 0 ? text.indexOf(' ') : dot;
  if (at <= 0 || at >= text.length - 1) return [text];
  return [text.slice(0, at).trim(), text.slice(at + 1).trim()];
}

/** 막대 아래의 이름. 글자를 키워도 둘째 줄이 잘리지 않게 줄 사이를 글자 크기에 맞춘다. */
function nameMark(name: string, x: string, frame: Frame): SVGElement {
  const lines = nameLines(name);
  const shifts = lines.length > 1 ? ['-1.15em', '1.15em'] : ['0'];
  return label(x, frame.height - 12, lines.map((line, index) => makeSvg('tspan', { x, dy: shifts[index] ?? '0' }, line)));
}

/** 막대 위나 아래에 적는 금액. 줄어든 단계는 막대 아래에 적는다. */
function amountMark(block: Block, x: string, frame: Frame): SVGElement {
  const { amount, total, from, to } = block;
  const sign = amount > 0 ? '+' : amount < 0 ? '-' : '';
  const y = amount < 0 && !total ? frame.y(Math.min(from, to)) + 13 : frame.y(Math.max(from, to)) - 7;
  const text = `${total ? '' : sign}${formatTick(Math.abs(toMan(amount)))}`;
  return label(x, y.toFixed(1), text, 'middle', 's-ch-cap-t');
}

/** 단계 하나의 막대. */
function blockMark({ from, to, amount, total, note }: Block, x: number, width: number, frame: Frame): SVGGElement {
  const height = Math.max(2, Math.abs(frame.y(from) - frame.y(to)));
  const step = amount < 0 ? DOWN_COLOR : UP_COLOR;
  const bar = roundTopBar(x, frame.y(Math.max(from, to)), width, height, 3, total ? TOTAL_COLOR : step);
  return makeSvg('g', { class: 's-ch-cgrp' }, note ? [bar, makeSvg('title', {}, note)] : [bar]);
}

/** 이 단계가 끝난 높이에서 다음 단계로 잇는 점선. */
function linkMark(block: Block, index: number, width: number, frame: Frame): SVGElement {
  const y = frame.y(block.to).toFixed(1);
  return makeSvg('line', {
    x1: (frame.center(index) + width / 2).toFixed(1), x2: (frame.center(index + 1) - width / 2).toFixed(1), y1: y, y2: y,
    stroke: 'var(--s-axis)', 'stroke-width': 1, 'stroke-dasharray': '3 3',
  });
}

function tipLines({ amount, total, to, note }: Block): TipLine[] {
  const main = {
    value: total ? wonText(amount) : signedWonText(amount), negative: amount < 0,
    label: total ? '기간 합계' : `누계 ${wonText(to)}`,
  };
  return note ? [main, { value: '', label: note }] : [main];
}

export function drawWaterfallChart(host: HTMLElement, tip: Tip, name: string, steps: readonly FlowStep[]): void {
  const blocks = blocksOf(steps);
  const ends = blocks.flatMap(({ from, to }) => [from, to]);
  const reach = { up: Math.max(0, ...ends), down: Math.max(0, ...ends.map((end) => -end)) };
  const frame = makeFrame(host.clientWidth || 420, chartHeight(), EDGE, blocks.length, reach);
  if (!frame) {
    fill(host);
    return;
  }
  const width = Math.max(6, Math.min(38, frame.band * 0.56));
  const bars = blocks.map((block, index) => blockMark(block, frame.center(index) - width / 2, width, frame));
  const marks = blocks.flatMap((block, index) => {
    const x = frame.center(index).toFixed(1);
    const next = blocks[index + 1];
    const link = next && !next.total ? [linkMark(block, index, width, frame)] : [];
    return [bars[index] ?? [], link, amountMark(block, x, frame), nameMark(block.label, x, frame)].flat();
  });
  fill(host, chartSvg(frame, name, marks, bars, tip, {
    title: (index) => blocks[index]?.label ?? '',
    lines: (index) => (blocks[index] ? tipLines(blocks[index]) : []),
  }));
}
