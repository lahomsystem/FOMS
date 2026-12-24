/** 예상 · 실제 추이 차트와 그 표. 막대 높이와 말풍선 숫자가 서버 값과 맞는지 본다. */

import { describe, expect, it, onTestFinished } from 'vitest';
import { isShown, need, press, textOf, textsOf } from '../support/screen';
import { AGGREGATES, aggregatesReply, day, openSummary, rowsOf, tipLines, tipOf } from './summary-screen';

const CHART = '#foms-settle-main-chart';
const NOTE = '[data-settlement-main-sub]';
const PREVIOUS = [{ label: '11/1', revenue: 50_000_000 }, { label: '11/2', revenue: 40_000_000 }];
const THREE_DAYS = {
  forecast: { buckets: [day(1, 20000, 10000, [4, 2]), day(2, 10000, 0, [2, 0]), day(3, 0, 0, [0, 0])] },
  prev_buckets: PREVIOUS,
};

/** 막대의 높이. 윗모서리가 둥근 길(`M왼쪽,바닥 … Q왼쪽,꼭대기`)에서 읽는다. */
function heightOf(bar: Element): number {
  const [, bottom, top] = /^M[-\d.]+,([-\d.]+) .*?Q[-\d.]+,([-\d.]+)/.exec(bar.getAttribute('d') ?? '') ?? [];
  return Math.round((Number(bottom) - Number(top)) * 10) / 10;
}

const heightsOf = (shell: HTMLElement): number[] => Array.from(shell.querySelectorAll(`${CHART} .s-cgrp path`), heightOf);
const linePoints = (shell: HTMLElement): number[][] => Array.from(shell.querySelectorAll(`${CHART} polyline`), (line) => (
  (line.getAttribute('points') ?? '').split(' ').map((spot) => Number(spot.split(',')[1]))));

describe('막대로 볼 때', () => {
  it('막대 높이가 금액에 비례하고, 0 인 날은 얇은 바닥만 남는다', async () => {
    const { shell } = await openSummary({ data: THREE_DAYS });
    expect(heightsOf(shell)).toEqual([266, 133, 133, 1.5]);
    expect(textsOf(shell, `${CHART} svg > .s-axis-t`)).toEqual(['5,000만', '1억', '1.5억', '2억']);
    expect(textsOf(shell, `${CHART} .s-cap-t`)).toEqual(['50.0%', '0.0%']);
    expect(textsOf(shell, `${CHART} .s-cgrp .s-axis-t`)).toEqual(['1일', '2일', '3일']);
  });

  it('예상 · 실제 막대와 범례가 같은 색이다', async () => {
    const { shell } = await openSummary({ data: THREE_DAYS });
    const bars = Array.from(shell.querySelectorAll(`${CHART} .s-cgrp path`), (bar) => bar.getAttribute('fill'));
    const marks = Array.from(shell.querySelectorAll<HTMLElement>('#foms-settle-main-legend i'), (mark) => mark.style.background);
    expect([bars.slice(0, 2), marks]).toEqual([['#bcd6f5', '#2a78d6'], ['#bcd6f5', '#2a78d6', '#8a94a3']]);
  });

  it.each([[768, '320'], [1080, '410'], [1400, '460']])('창 높이가 %i이면 차트 높이는 %s이다', async (value, height) => {
    const original = Object.getOwnPropertyDescriptor(window, 'innerHeight')!;
    onTestFinished(() => { Object.defineProperty(window, 'innerHeight', original); });
    Object.defineProperty(window, 'innerHeight', { configurable: true, value });
    const { shell } = await openSummary();
    expect(need(shell, `${CHART} svg`).getAttribute('height')).toBe(height);
  });

  it('아주 작은 금액도 막대가 3px 은 보인다', async () => {
    const { shell } = await openSummary({ data: { forecast: { buckets: [day(1, 20000), day(2, 1)] } } });
    expect(heightsOf(shell).slice(2)).toEqual([3, 3]);
  });

  it('막대에 마우스를 올리면 그날의 숫자와 앞 기간 값을 보이고, 벗어나면 감춘다', async () => {
    const { shell } = await openSummary({ data: THREE_DAYS });
    const [first, , third] = shell.querySelectorAll(`${CHART} .s-ghit`);
    expect(tipOf(shell, first!)).toEqual([
      '12월 1일 · 시공일 기준', '2억 예상', '1억 실제', '50.0% 달성률', '2 / 4건 실제 / 예상 건수', '5,000만 11/1 실제',
    ]);
    expect(tipOf(shell, third!)).toEqual(['12월 3일 · 시공일 기준', '0 예상', '0 실제', '— 달성률', '0 / 0건 실제 / 예상 건수']);
    third!.dispatchEvent(new PointerEvent('pointerleave'));
    expect(tipLines(shell)).toEqual([]);
  });

  it('앞 기간이 막대보다 훨씬 크면 축을 1.5배까지만 늘리고, 넘친 자리에 표시를 남긴다', async () => {
    const { shell } = await openSummary({ data: {
      forecast: { buckets: [day(1, 100), day(2, 100)] }, prev_buckets: [{ label: '11/1', revenue: 9_000_000 }, { label: '11/2', revenue: 500_000 }],
    } });
    expect(textsOf(shell, `${CHART} svg > .s-axis-t`)).toEqual(['50만', '100만', '150만']);
    expect(shell.querySelectorAll(`${CHART} .s-clip-mark`)).toHaveLength(1);
    expect(linePoints(shell)[0]![0]).toBe(26);
  });

  it('표에도 같은 숫자를 적고, 앞 기간 자료가 없는 날은 줄표로 둔다', async () => {
    const { shell } = await openSummary({ data: THREE_DAYS });
    expect(rowsOf(shell, '#foms-settle-main-table')).toEqual([
      ['구간', '예상 (만원)', '실제 (만원)', '달성률', '건수 (실제/예상)', '이전 실제 (만원)'],
      ['12/1', '20,000', '10,000', '50.0%', '2 / 4', '5,000'],
      ['12/2', '10,000', '0', '0.0%', '0 / 2', '4,000'],
      ['12/3', '0', '0', '—', '0 / 0', '—'],
    ]);
  });

  it.each([
    { count: 16, labels: 16, captions: 16, last: '16일' },
    { count: 30, labels: 7, captions: 0, last: '30일' },
  ])('날수가 $count 이면 적는 날짜 수는 $labels, 달성률 수는 $captions 이다', async ({ count, labels, captions, last }) => {
    const buckets = Array.from({ length: count }, (_, index) => day(index + 1, 100));
    const { shell } = await openSummary({ data: { forecast: { buckets } } });
    const names = textsOf(shell, `${CHART} .s-cgrp .s-axis-t`);
    expect([names.length, names[names.length - 1], shell.querySelectorAll(`${CHART} .s-cap-t`).length]).toEqual([labels, last, captions]);
  });

  it('여러 달을 볼 때는 어느 달인지 알게 월까지 적는다', async () => {
    const { shell } = await openSummary({ data: { range: { date_from: '2026-11-20', date_to: '2026-12-10' } } });
    expect(textsOf(shell, `${CHART} .s-cgrp .s-axis-t`)).toEqual(['12/1']);
  });
});

describe('비교와 누적', () => {
  it('이전 기간 비교를 끄면 서버에 다시 묻지 않고 선 · 범례 · 표에서 앞 기간을 뺀다', async () => {
    const { shell, server } = await openSummary({ data: THREE_DAYS });
    expect(textOf(shell, NOTE)).toBe('12월 일별(막대) vs 11월 실제(라인) · 시공일 기준');
    expect(textsOf(shell, '#foms-settle-main-legend .s-lg')).toEqual(['예상', '실제', '11월 실제']);
    expect(linePoints(shell)).toHaveLength(1);
    await press(shell, '[data-settlement-compare]');
    expect(textOf(shell, NOTE)).toBe('12월 일별 · 시공일 기준 · 출고가');
    expect(textsOf(shell, '#foms-settle-main-legend .s-lg')).toEqual(['예상', '실제']);
    expect(linePoints(shell)).toHaveLength(0);
    expect(rowsOf(shell, '#foms-settle-main-table')[1]).toHaveLength(5);
    expect(server.requests).toHaveLength(1);
  });

  it('누적 보기는 날마다 더한 값을 선으로 그리고, 화살표 키로 하루씩 짚는다', async () => {
    const { shell } = await openSummary({ data: THREE_DAYS });
    await press(shell, '[data-settlement-cumulative]');
    expect(textOf(shell, NOTE)).toBe('12월 누적 vs 11월 실제 누적 · 시공일 기준');
    const [previous, expected, actual] = linePoints(shell);
    expect([previous!.length, expected![2]! < expected![0]!, actual![0] === actual![2]]).toEqual([2, true, true]);
    const area = shell.querySelector(`${CHART} .s-hit`)!;
    area.dispatchEvent(new Event('focus'));
    expect(tipLines(shell)).toEqual(['12월 3일 · 시공일 기준 · 누적', '3억 예상 누적', '1억 실제 누적']);
    area.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }));
    expect(tipLines(shell)).toEqual(['12월 2일 · 시공일 기준 · 누적', '3억 예상 누적', '1억 실제 누적', '9,000만 이전 실제 누적']);
  });
});

it('누적은 날마다 볼 때만 켤 수 있어, 주별로 바꾸면 꺼지고 잠긴다', async () => {
  const { shell } = await openSummary({ data: THREE_DAYS });
  await press(shell, '[data-settlement-cumulative]');
  await press(shell, '[data-settlement-granularity="week"]');
  const button = need<HTMLButtonElement>(shell, '[data-settlement-cumulative]');
  expect([button.getAttribute('aria-pressed'), button.disabled, heightsOf(shell).length]).toEqual(['false', true, 4]);
});

describe('차트 아래 안내', () => {
  it('시공일 잡힌 주문이 없는 기간으로 옮기면 앞서 그린 차트와 표를 비우고 까닭을 적는다', async () => {
    const { shell, server } = await openSummary({ data: THREE_DAYS });
    expect(heightsOf(shell)).toHaveLength(4);
    server.on(AGGREGATES, () => aggregatesReply({ forecast: { buckets: [day(1, 0, 0, [0, 0])] } }));
    await press(shell, '[data-settlement-granularity="week"]');
    expect(textOf(shell, NOTE)).toBe('시공일 기준 · 이 기간에 시공일이 잡힌 주문이 없습니다');
    expect([isShown(shell, '[data-settlement-empty="buckets"]'), isShown(shell, '#foms-settle-main-table')]).toEqual([true, false]);
    expect(textOf(shell, CHART)).toBe('');
  });

  it.each([
    { count: 0, shown: false },
    { count: 2, shown: true },
  ])('완료일을 모르는 주문 수가 $count 이면 안내를 보일지: $shown', async ({ count, shown }) => {
    const { shell } = await openSummary({ data: { unknown_completion: { count, amount: 1_230_000 } } });
    const notes = ['[data-settlement-unknown-completion]', '[data-settlement-an-unknown-completion]'];
    expect(notes.map((note) => isShown(shell, note))).toEqual([shown, shown]);
    if (shown) expect(textOf(shell, notes[0]!)).toMatch(/^완료일 미상 2건 · 123만원 — /);
  });
});
