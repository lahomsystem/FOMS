/** 네이버 탭의 그래프 둘: 날마다의 정산 금액과, 결제한 금액이 정산 금액이 되기까지. */

import { describe, expect, it, onTestFinished, vi } from 'vitest';
import type { DailyBucket, Dashboard, WaterfallStep } from '../../../frontend/settlement/channel/model';
import { need, textOf, textsOf } from '../support/screen';
import { openChannel, wait } from './channel-screen';

const DAILY = '#foms-settle-ch-daily';
const FLOW = '#foms-settle-ch-waterfall';
const DAILY_BARS = `${DAILY} g.s-ch-cgrp`;
const [NORMAL, QUICK, RESTORE] = ['#104281', '#2a78d6', '#86b6ef'];

const day = (date: string, changes: Partial<DailyBucket> = {}): DailyBucket => ({ date, completed: false, ...changes });
const days = (count: number, normal: number): DailyBucket[] => (
  Array.from({ length: count }, (_, index) => day(`2026-12-${String(index + 1).padStart(2, '0')}`, { normal }))
);

async function openDaily(daily: DailyBucket[], changes: Partial<Dashboard> = {}): Promise<HTMLElement> {
  return (await openChannel({ data: { daily, ...changes } })).shell;
}

async function openFlow(...steps: [string, number, string?][]): Promise<HTMLElement> {
  const waterfall: WaterfallStep[] = steps.map(([label, amount, key = label]) => ({ key, label, amount }));
  return (await openChannel({ data: { waterfall } })).shell;
}

/** 폭이 좁은 화면을 흉내 낸다. 시험 환경에는 화면 폭이 없다. */
function setWidth(value: number): void {
  Object.defineProperty(HTMLElement.prototype, 'clientWidth', { configurable: true, value });
  onTestFinished(() => { Reflect.deleteProperty(HTMLElement.prototype, 'clientWidth'); });
}

/** 막대 하나의 위와 아래 높이. 아래로 갈수록 큰 수다. */
function spanOf(bar: Element): { top: number; bottom: number } {
  if (bar.tagName === 'rect') {
    const top = Number(bar.getAttribute('y'));
    return { top, bottom: top + Number(bar.getAttribute('height')) };
  }
  const heights = (bar.getAttribute('d') ?? '').match(/,(-?[\d.]+)/g)!.map((text) => Number(text.slice(1)));
  return { top: Math.min(...heights), bottom: Math.max(...heights) };
}

const spans = (root: ParentNode, selector: string) => Array.from(root.querySelectorAll(selector), spanOf);

/** 눈금 글자마다 그 선의 높이. */
function ticks(root: ParentNode, card: string): Map<string, number> {
  const names = Array.from(root.querySelectorAll(`${card} text.s-ch-axis-t[text-anchor="end"]`));
  return new Map(names.map((name) => [name.textContent, Number(name.getAttribute('y')) - 3.5]));
}

/** 묶음에 마우스를 올렸을 때 뜨는 말풍선. 첫 줄이 제목이다. */
function tipOf(shell: HTMLElement, card: string, index: number): string[] {
  const area = shell.querySelectorAll(`${card} rect.s-ch-ghit`)[index]!;
  area.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: 10, clientY: 10 }));
  const tip = need(shell, '.s-ch-tip.s-ch-on');
  const rows = Array.from(tip.querySelectorAll('.s-ch-tip-row'), (row) => textsOf(row, '.s-ch-tip-val, .s-ch-tip-lbl').join(' '));
  return [...textsOf(tip, '.s-ch-tip-title'), ...rows];
}

describe('일별 정산 막대', () => {
  it('일반 · 빠른 정산 · 공제 환급을 차례로 쌓고 음수는 0 선 아래로 그린다', async () => {
    const shell = await openDaily([day('2026-12-01', { normal: 4_000_000, quick: 2_000_000, deduction_restore: -1_000_000 })]);
    const parts = Array.from(shell.querySelectorAll(`${DAILY_BARS} > *`));
    expect(parts.map((part) => [part.tagName, part.getAttribute('fill')]))
      .toEqual([['rect', NORMAL], ['path', QUICK], ['rect', RESTORE]]);
    const [normal, quick, restore] = parts.map(spanOf);
    const zero = ticks(shell, DAILY).get('0')!;
    expect(normal!.bottom).toBeCloseTo(zero, 0);
    expect(quick!.bottom).toBeCloseTo(normal!.top, 0);
    expect(restore!.top).toBeCloseTo(zero, 0);
    expect((normal!.bottom - normal!.top) / (quick!.bottom - quick!.top)).toBeCloseTo(2, 1);
  });

  it('눈금은 0 위로 넷, 아래로 둘 안쪽으로 나누고 짧은 금액으로 적는다', async () => {
    const shell = await openDaily([day('2026-12-01', { normal: 390_000_000, deduction_restore: -90_000_000 })]);
    expect([...ticks(shell, DAILY).keys()]).toEqual(['0', '1억', '2억', '3억', '4억', '-5,000만', '-1억']);
  });

  it('0원인 날도 바닥에 얇은 막대를 깐다', async () => {
    const shell = await openDaily([day('2026-12-01', { normal: 100 }), day('2026-12-02')]);
    const bar = need<HTMLElement>(shell, `${DAILY_BARS} rect[fill="var(--s-zero-bar)"]`);
    expect([bar.getAttribute('height'), shell.querySelectorAll(`${DAILY_BARS} rect`).length]).toEqual(['1.5', 1]);
  });

  it.each<[string, DailyBucket[], string]>([
    ['날이 하나도 없으면', [], '이 기간에 적재된 정산 일자가 없습니다.'],
    ['모든 날이 0원이면', [day('2026-12-01', { normal: 0 }), day('2026-12-02')], '이 기간에 기록된 정산 금액이 모두 0 원입니다 (2일).'],
  ])('%s 빈 그림 대신 글로 알린다', async (_, daily, text) => {
    const shell = await openDaily(daily);
    expect([textOf(shell, `${DAILY} .s-ch-empty b`), shell.querySelector(`${DAILY} svg`)]).toEqual([text, null]);
  });

  it.each([
    ['day', '2026-09-01', '9/1'], ['week', '2026-09-01', '9/1주'], ['month', '2026-08', '8월'],
  ])('막대 아래 이름은 %s 로 볼 때 %s 을 %s 로 적는다', async (granularity, date, name) => {
    const shell = await openDaily([day(date, { normal: 100 })], { granularity });
    expect(textsOf(shell, `${DAILY} text[text-anchor="middle"]`)).toEqual([name]);
  });

  it.each([[12, 1], [13, 2]])('%i일 치 그림에는 날짜를 %i일마다 하나씩 적는다', async (count, step) => {
    const names = textsOf(await openDaily(days(count, 100)), `${DAILY} text[text-anchor="middle"]`);
    expect(names).toEqual(Array.from({ length: count }, (_, index) => index + 1).filter((date) => (date - 1) % step === 0).map((date) => `12/${date}`));
  });

  it('좁은 화면에서도 막대와 짚는 자리가 그림 안에 들어간다', async () => {
    setWidth(330);
    const shell = await openDaily(days(30, 100));
    const areas = Array.from(shell.querySelectorAll(`${DAILY} rect.s-ch-ghit`));
    const last = areas[29]!;
    expect(need(shell, `${DAILY} svg`).getAttribute('width')).toBe('330');
    expect(Number(last.getAttribute('x')) + Number(last.getAttribute('width'))).toBeCloseTo(318, 0);
  });
});

describe('앞 기간 비교 선', () => {
  const before = (...amounts: number[]): Partial<Dashboard> => (
    { daily_prev: amounts.map((amount, index) => day(`2026-10-0${index + 2}`, { settle_amount: amount })) }
  );
  const LINE = `${DAILY} [stroke-dasharray="6 5"]`;

  it('막대와 같은 눈금에 점선으로 잇는다', async () => {
    const shell = await openDaily(days(2, 1_000_000), before(1_000_000, 500_000, 700_000));
    const heights = (need(shell, LINE).getAttribute('points') ?? '').trim().split(/\s+/).map((at) => Number(at.split(',')[1]));
    const [bar] = spans(shell, `${DAILY_BARS} > *`);
    expect(heights).toHaveLength(2);
    expect(heights[0]).toBeCloseTo(bar!.top, 0);
    expect(heights[1]! - bar!.top).toBeCloseTo((bar!.bottom - bar!.top) / 2, 0);
  });

  it('앞 기간이 하루뿐이면 막대만 그린다', async () => {
    const shell = await openDaily(days(2, 1_000_000), before(500_000));
    expect([spans(shell, `${DAILY_BARS} > *`).length, shell.querySelector(LINE)]).toEqual([2, null]);
  });

  it('비교 선이 막대보다 훨씬 커도 축은 막대의 1.5배까지만 늘리고 넘친 자리를 표시한다', async () => {
    const shell = await openDaily(days(2, 1_000_000), before(9_000_000, 500_000));
    expect([...ticks(shell, DAILY).keys()]).toEqual(['0', '50만', '100만', '150만']);
    expect(textsOf(shell, `${DAILY} path.s-ch-clip`)).toEqual(['축 위로 넘어간 구간입니다. 값은 툴팁에서 확인하세요.']);
  });
});

describe('말풍선', () => {
  it('짚은 날의 금액을 나눠 적고 앞 기간 금액을 덧붙이며, 떠나면 거둔다', async () => {
    const shell = await openDaily(
      [day('2026-12-01', { completed: true, normal: 700, quick: 500, deduction_restore: -200, settle_amount: 1000, commission: -60 })],
      { daily_prev: [day('2026-10-02', { settle_amount: 800 })] },
    );
    expect(tipOf(shell, DAILY, 0)).toEqual([
      '2026-12-01 (정산 완료)', '₩700 일반 정산', '₩500 빠른 정산', '-₩200 공제 환급', '₩1,000 정산 금액', '-₩60 수수료',
      '₩800 전기 2026-10-02',
    ]);
    expect(textsOf(shell, '.s-ch-tip .s-ch-neg')).toEqual(['-₩200', '-₩60']);
    need(shell, `${DAILY} rect.s-ch-ghit`).dispatchEvent(new PointerEvent('pointerleave'));
    expect([need(shell, '.s-ch-tip').classList.contains('s-ch-on'), need(shell, DAILY_BARS).classList.contains('s-ch-on')])
      .toEqual([false, false]);
  });

  it.each<[string, Partial<DailyBucket>, string]>([
    ['하나도 안 끝난', { settled_amount: 0 }, '2026-12-01 (정산 예정)'],
    ['일부만 끝난', { settled_amount: 300, expected_amount: 700 }, '2026-12-01 (일부 완료 — 완료 ₩300 · 미입금 ₩700)'],
  ])('%s 묶음은 제목에 그렇게 적고, 앞 기간이 없으면 그 줄을 빼 둔다', async (_, changes, title) => {
    const tip = tipOf(await openDaily([day('2026-12-01', { normal: 1000, ...changes })]), DAILY, 0);
    expect([tip[0], tip.length]).toEqual([title, 6]);
  });

  it('오른쪽 끝에서는 왼쪽으로 넘겨 창 밖으로 나가지 않게 한다', async () => {
    const shell = await openDaily(days(1, 100));
    const area = need(shell, `${DAILY} rect.s-ch-ghit`);
    const at = (x: number): string => {
      area.dispatchEvent(new PointerEvent('pointermove', { clientX: x, clientY: 10 }));
      return need(shell, '.s-ch-tip').style.getPropertyValue('--s-ch-tip-x');
    };
    expect([at(100), at(window.innerWidth - 10)]).toEqual(['114px', `${window.innerWidth - 22}px`]);
  });
});

it('창 폭이 바뀌면 두 그래프를 새 폭으로 다시 그린다', async () => {
  const watched = new Map<Element, () => void>();
  vi.stubGlobal('ResizeObserver', class {
    constructor(private readonly onResize: () => void) {}
    observe(target: Element): void { watched.set(target, this.onResize); }
    disconnect(): void { watched.clear(); }
  });
  onTestFinished(() => { vi.unstubAllGlobals(); });
  const { shell } = await openChannel({ data: { daily: days(3, 100), waterfall: [{ key: 'a', label: '시험 금액', amount: 100 }] } });
  setWidth(700);
  for (const chart of [DAILY, FLOW]) watched.get(need(shell, chart))!();
  await wait(200);
  expect([DAILY, FLOW].map((chart) => need(shell, `${chart} svg`).getAttribute('width'))).toEqual(['700', '700']);
});

describe('정산 구성 막대', () => {
  it('앞 막대가 끝난 높이에서 이어 그리고, 마지막 합계는 0 에서 시작한다', async () => {
    const shell = await openFlow(['결제 정산액', 10_000_000], ['수수료', -4_000_000], ['지급 보류·한도', 1_000_000], ['정산 금액', 7_000_000]);
    const bars = Array.from(shell.querySelectorAll(`${FLOW} g.s-ch-cgrp > path`));
    expect(bars.map((bar) => bar.getAttribute('fill'))).toEqual(['#2a78d6', '#eb6834', '#2a78d6', '#104281']);
    const [paid, fee, held, total] = bars.map(spanOf);
    const zero = ticks(shell, FLOW).get('0')!;
    expect([fee!.top, held!.bottom, held!.top]).toEqual([
      expect.closeTo(paid!.top, 0), expect.closeTo(fee!.bottom, 0), expect.closeTo(total!.top, 0),
    ]);
    expect([paid!.bottom, total!.bottom]).toEqual([expect.closeTo(zero, 0), expect.closeTo(zero, 0)]);
    expect(shell.querySelectorAll(`${FLOW} line[stroke-dasharray="3 3"]`)).toHaveLength(2);
  });

  it('막대에는 짧은 금액을, 아래 줄에는 부호를 붙인 금액을 적고 합계에는 부호를 뺀다', async () => {
    const shell = await openFlow(['결제 정산액', 8_380_000], ['수수료', -1_230_000], ['정산 금액', 7_150_000]);
    expect(textsOf(shell, `${FLOW} text.s-ch-cap-t`)).toEqual(['+838만', '-123만', '715만']);
    expect(textsOf(shell, `${FLOW} .s-ch-step`)).toEqual(['결제 정산액+₩8,380,000', '수수료-₩1,230,000', '정산 금액₩7,150,000']);
    expect(textsOf(shell, `${FLOW} .s-ch-step--total .s-ch-step-lbl`)).toEqual(['정산 금액']);
    expect(textsOf(shell, `${FLOW} .s-ch-step .s-ch-neg`)).toEqual(['-₩1,230,000']);
  });

  it('이름은 가운뎃점이나 빈칸에서 두 줄로 나눈다', async () => {
    const shell = await openFlow(['결제 정산액', 100], ['수수료', -20], ['지급 보류·한도', -10], ['정산 금액', 70]);
    const names = Array.from(shell.querySelectorAll(`${FLOW} text[text-anchor="middle"]:not(.s-ch-cap-t)`));
    expect(names.map((name) => textsOf(name, 'tspan'))).toEqual([['결제', '정산액'], ['수수료'], ['지급 보류', '한도'], ['정산', '금액']]);
  });

  it('말풍선에 여기까지의 누계를 적고, 혜택 정산에는 상세가 없다는 안내를 붙인다', async () => {
    const shell = await openFlow(['결제 정산액', 1000], ['혜택 정산', -300, 'benefit'], ['정산 금액', 700]);
    const guide = '혜택 정산의 항목별 상세는 API 가 제공하지 않습니다(스마트스토어센터 엑셀에서만 확인).';
    expect([0, 1, 2].map((index) => tipOf(shell, FLOW, index))).toEqual([
      ['결제 정산액', '+₩1,000 누계 ₩1,000'], ['혜택 정산', '-₩300 누계 ₩700', ` ${guide}`], ['정산 금액', '₩700 기간 합계'],
    ]);
    expect(textsOf(shell, `${FLOW} g title`)).toEqual([guide]);
  });

  it('합계가 0 아래로 내려가면 음수 눈금까지 그린다', async () => {
    const shell = await openFlow(['결제 정산액', 1_000_000], ['취소', -3_000_000], ['정산 금액', -2_000_000]);
    const [, , total] = spans(shell, `${FLOW} g.s-ch-cgrp > path`);
    expect(total!.top).toBeCloseTo(ticks(shell, FLOW).get('0')!, 0);
    expect(total!.bottom).toBeCloseTo(ticks(shell, FLOW).get('-200만')!, 0);
  });

  it('자료가 없으면 그림 대신 글로 알린다', async () => {
    const shell = await openFlow();
    expect(textOf(shell, `${FLOW} .s-ch-empty b`)).toBe('이 기간에 정산 구성 데이터가 없습니다.');
  });
});
