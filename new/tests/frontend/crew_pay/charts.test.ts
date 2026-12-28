/** 그래프를 옛것과 같은 화면에 띄워 막대 · 눈금 · 풍선까지 견준다. 이름은 모두 지어낸 것이다. */

import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { Tab } from '../../../frontend/crew_pay/tab/state';
import { need, settled } from '../support/screen';
import { fixToday } from './support';
import type { Opened, Setup } from './support';
import { PEOPLE, day, expectSame, monthReply, person, yearReply } from './table-support';

const TOGGLE = '[data-settlement-ip-charts-toggle]';
const CHARTS = '[data-settlement-ip-charts]';
const YEAR_SEARCH = '?ip_mode=year&ip_year=2026';

let newTab: Tab | null = null;

/** 달 화면을 그릴 때마다 그래프를 부르는 일은 마감 조각이 한다. 그 조각이 오기 전에는 여기서 부른다. */
function callFromClosing(): void {
  vi.doMock('../../../frontend/crew_pay/tab/state', async (original) => {
    const real = await original<{ createTab(root: HTMLElement): Tab }>();
    return {
      ...real,
      createTab: (root: HTMLElement) => {
        const tab = real.createTab(root);
        newTab = tab;
        tab.parts.closing = { ...tab.parts.closing, draw: () => { tab.parts.charts.draw(); } };
        return tab;
      },
    };
  });
}

/** 지금 켜진 탭이 받아 둔 달을 비운다. */
function emptyMonth(): void {
  const old = (window as unknown as { FomsSettleInstallerPay?: { mounts: { state: { data: object } }[] } }).FomsSettleInstallerPay;
  const state = old ? old.mounts[0]?.state : newTab?.state;
  Object.assign(state?.data ?? {}, { people: [] });
}

/** 창 크기를 바꾼 뒤 다시 그릴 때까지 기다린다. */
const afterResize = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 200); });

/** 자리의 폭을 정한다. 0 이면 그래프가 스스로 정한 폭을 쓴다. */
function setWidth(width: number): void {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(width);
}

const charts = ({ root }: Opened): HTMLElement => need(root, CHARTS);
const toggle = ({ root }: Opened): void => { need(root, TOGGLE).click(); };
const pathsOf = (opened: Opened): number => charts(opened).querySelectorAll('path').length;
const boxTexts = (opened: Opened): string[] => Array.from(charts(opened).querySelectorAll('.s-ipc-box'), (box) => box.textContent ?? '');
/** 막대마다의 설명. */
const labelsOf = (opened: Opened): string[] => Array.from(charts(opened).querySelectorAll('.s-ipc-hit'), (bar) => bar.getAttribute('aria-label') ?? '');

interface Seen { html: string; paths: number; boxes: string[]; labels: string[] }
const seenOf = (opened: Opened): Seen => ({ html: charts(opened).innerHTML, paths: pathsOf(opened), boxes: boxTexts(opened), labels: labelsOf(opened) });

async function openedSame(setupOf: () => Setup, then: (opened: Opened) => Promise<unknown> | void = () => undefined): Promise<Seen> {
  const { seen } = await expectSame(setupOf, async (opened) => {
    toggle(opened);
    await then(opened);
    return seenOf(opened);
  });
  return seen as Seen;
}

const line = (amount: unknown, category: string | null, extra: object = {}): object => ({ amount, category, ...extra });
/** 줄마다 조건이 다른 하루들. */
const DAYS = [
  day('2026-11-05', {
    product_amount: 210000, fill: '30000', freight: 15000, extras_total: 40000,
    lines: [line(120000, '붙박이장'), line('90000', '싱크대'), line(50000, null), line(null, '싱크대'), line(70000, '거실장', { checks: ['자수 없음'] })],
    as_lines: [line(30000, null), line(99000, null, { absent: true }), line(88000, null, { checks: ['주소 없음'] }), line(null, null)],
    manuals: [{ work: 11000, freight: 7000 }, { work: null, freight: 'x' }],
  }),
  day('2026-11-05', { product_amount: 100000, freight: null, extras_total: null, lines: [line(33333, '아주 긴 이름의 맞춤 수납 분류')] }),
  day('2026-11-06', { product_amount: 0, fill: 0, freight: 0, extras_total: -3000 }),
  day('2026-11-07', { product_amount: 200000, freight: 0, extras_total: -50000, manuals: undefined, lines: undefined, as_lines: undefined }),
  day('2026-11-30', { product_amount: 5, freight: 1, extras_total: 1 }),
];
const RICH = [
  person('하늘', { days: DAYS, total: 1234567.6, adjustment: -12000 }),
  person('이름이아주긴기사님', { days: [day('2026-11-06', { product_amount: 640000 })], total: 5, extras: null }),
  person('나루', { total: -40000, adjustment: 3000, days: [] }),
  person('바다', { total: 0, days: undefined }),
  person('노을', { total: 5, days: [] }),
];

const months = [
  { month: '2026-01', closed: true, construction: 5000000, freight: 200000, extras: 100000 },
  { month: '2026-02', closed: false, construction: '9000000.5', freight: null, extras: -20000 },
  { month: '2026-04', construction: 0, freight: 0, extras: 0 },
  { month: '2025-12', construction: 99000000 },
];
const yearPeople = [
  { name: '하늘', total: 100, net: 90, months: {} }, { name: '가람', total: '14300000', net: null, months: {} }, { name: '나루', total: null, net: 0, months: {} },
];
const year = (extra: object = {}): Setup => ({ search: YEAR_SEARCH, replies: yearReply({ year: '2026', months, people: yearPeople, summary: {}, ...extra }) });

fixToday();
beforeEach(() => {
  callFromClosing();
  setWidth(0);
  return () => {
    newTab = null;
    vi.restoreAllMocks();
    vi.doUnmock('../../../frontend/crew_pay/tab/state');
  };
});

describe('펴고 접기', () => {
  it('처음에는 접혀 있고 그리지 않는다', async () => {
    const { seen } = await expectSame(() => ({}), (opened) => Promise.resolve([charts(opened).hidden, pathsOf(opened), need(opened.root, TOGGLE).textContent]));
    expect(seen).toEqual([true, 0, '그래프 보기 ▾']);
  });

  it('펴면 그리고 다시 접으면 감춘다', async () => {
    const { seen } = await expectSame(() => ({}), (opened) => {
      const looks = [0, 1, 2].map(() => {
        toggle(opened);
        const button = need(opened.root, TOGGLE);
        return [charts(opened).hidden, pathsOf(opened) > 0, button.textContent, button.getAttribute('aria-expanded')];
      });
      return Promise.resolve(looks);
    });
    expect(seen).toEqual([[false, true, '그래프 접기 ▴', 'true'], [true, true, '그래프 보기 ▾', 'false'], [false, true, '그래프 접기 ▴', 'true']]);
  });
});

describe('달과 날', () => {
  it('금액 모양이 저마다 다른 줄을 같은 막대로 그린다', async () => {
    const seen = await openedSame(() => ({ replies: monthReply({ people: RICH }) }));
    // 210000 + 30000 + AS 30000 + 직접 11000 + 다른 줄 100000, 운임 15000 + 7000.
    expect(seen.labels).toContain('11/05 (목) 시공비 381,000원, 운임 22,000원, 추가 40,000원, 합계 443,000원');
    expect(seen.labels).toContain('싱크대 시공비 90,000원 · 30.7%');
    expect(seen.labels).toContain('11/01 (일) 시공 없음 ');
  });

  it('값이 비었거나 글로 온 사람들도 같다', async () => {
    await openedSame(() => ({ replies: monthReply({ people: PEOPLE }) }));
  });

  it.each([500, 900, 1400])('자리 폭이 %i 일 때도 같다', async (width) => {
    setWidth(width);
    const { html } = await openedSame(() => ({ replies: monthReply({ people: RICH }) }));
    expect(html).toContain(`<svg width="${width}"`);
  });

  it.each([1, 199999, 200000, 750000, 800001, 1300000, 2000001, 6500000, 31000000])('하루 %i원이면 눈금이 같다', async (amount) => {
    await openedSame(() => ({ replies: monthReply({ people: [person('하늘', { days: [day('2026-11-05', { product_amount: amount, freight: 0 })] })] }) }));
  });

  it('사람이 없으면 까닭만 적는다', async () => {
    const { paths, boxes } = await openedSame(() => ({}), async () => {
      // 사람이 없는 달은 그래프 단추까지 감춰진다. 펴 둔 채 비었을 때만 이 글이 보인다.
      emptyMonth();
      window.dispatchEvent(new Event('resize'));
      await afterResize();
    });
    expect(paths).toBe(0);
    expect(boxes).toEqual(Array(3).fill('이 기간에는 시공 내역이 없습니다.'));
  });

  it('모두 0원이거나 0원보다 적으면 막대가 없다', async () => {
    const zero = day('2026-11-05', { product_amount: 0, freight: 0, lines: [line(0, '붙박이장'), line(-5000, '싱크대')] });
    const { paths, boxes } = await openedSame(() => ({ replies: monthReply({ people: [person('하늘', { total: 0, days: [zero] }), person('가람', { total: -70000, days: [] })] }) }));
    expect(paths).toBe(0);
    expect(boxes[2]).toBe('시공비가 잡힌 제품이 없습니다.');
  });

  it('한 사람만 골라도 그래프는 모두를 그린다', async () => {
    const { labels } = await openedSame(() => ({ search: `?ip_w=${encodeURIComponent('하늘')}`, replies: monthReply({ people: RICH }) }));
    expect(labels.filter((label) => label.startsWith('나루'))).toHaveLength(1);
  });

  // 달마다 날 수가 다르고, 셋째는 아직 오지 않은 달이다.
  it.each([
    ['?ip_mode=day&ip_month=2026-11&ip_day=2026-11-05', '고른 날만 채워집니다', 30], ['?ip_month=2024-02', '월 보기는 하루씩 보여 줍니다', 29],
    ['?ip_month=2027-02', '월 보기는 하루씩 보여 줍니다', 28],
  ])('%s 주소로 열어도 같다', async (search, note, days) => {
    const { html, labels } = await openedSame(() => ({ search, replies: monthReply({ people: RICH }) }));
    expect(html).toContain(note);
    expect(labels.filter((label) => /^\d\d\/\d\d /.test(label))).toHaveLength(days);
  });
});

describe('한 해', () => {
  it('달마다 한 칸씩 그리고 마감했는지 적는다', async () => {
    const { labels } = await openedSame(() => year());
    expect(labels).toContain('2026년 1월 시공비 5,000,000원, 운임 200,000원, 추가 100,000원, 합계 5,300,000원, 상태 마감한 달');
    expect(labels).toContain('2026년 4월 시공 없음 ');
  });

  it.each([{ months: [] }, { months: undefined }, { people: [] }, { people: undefined }, { year: undefined }])('빈 곳이 있는 답 %o', async (extra) => {
    const { html } = await openedSame(() => year(extra));
    expect(html).toContain('s-ipc-empty');
  });
});

describe('풍선과 창 크기', () => {
  const place = (left: number, top: number): DOMRect => new DOMRect(left, top, 40, 20);
  const move = (target: Element, x: number, y: number): boolean => target.dispatchEvent(new MouseEvent('mousemove', { bubbles: true, clientX: x, clientY: y }));
  const balloonOf = (opened: Opened): string => need(charts(opened), '.s-ipc-tip').outerHTML;

  it('마우스 옆이나 막대 위에 뜨고, 벗어나면 사라진다', async () => {
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: Element) {
      return this.classList.contains('s-ipc') ? place(100, 50) : place(333, 222);
    });
    vi.spyOn(window, 'getComputedStyle').mockReturnValue({ zoom: '0.8' } as unknown as CSSStyleDeclaration);
    const { seen } = await expectSame(() => ({ replies: monthReply({ people: RICH }) }), (opened) => {
      toggle(opened);
      const looks: string[] = [];
      const look = (): void => { looks.push(balloonOf(opened)); };
      const bar = need<HTMLElement>(charts(opened), '.s-ipc-hit');
      move(bar.querySelector('rect') as Element, 300, 200); look();
      move(need(charts(opened), '.s-ipc-title'), 10, 10); look();
      bar.dispatchEvent(new FocusEvent('focusin', { bubbles: true })); look();
      bar.dispatchEvent(new FocusEvent('focusout', { bubbles: true })); look();
      move(bar, 0, 90); look();
      charts(opened).dispatchEvent(new MouseEvent('mouseleave')); look();
      move(bar, 300, 200); toggle(opened); look();
      return Promise.resolve(looks);
    });
    const looks = seen as string[];
    expect(looks.map((html) => html.includes('hidden'))).toEqual([false, true, false, true, false, true, true]);
    expect(looks[0]).toContain('--tx: 264px');
    expect(looks[2]).toContain('--tx: 330px');
  });

  it('창 크기를 바꾸면 잠시 뒤 폭에 맞춰 다시 그린다', async () => {
    const { seen } = await expectSame(() => { setWidth(700); return {}; }, async (opened) => {
      toggle(opened);
      setWidth(1000);
      window.dispatchEvent(new Event('resize'));
      const widthNow = (): string | null | undefined => charts(opened).querySelector('svg')?.getAttribute('width');
      const before = widthNow();
      await afterResize();
      return [before, widthNow()];
    });
    expect(seen).toEqual(['700', '1000']);
  });

  it('접혀 있으면 창 크기를 바꿔도 그리지 않는다', async () => {
    const { seen } = await expectSame(() => ({}), async (opened) => {
      window.dispatchEvent(new Event('resize'));
      await afterResize();
      await settled();
      return charts(opened).innerHTML.trim();
    });
    expect(seen).toBe('');
  });
});
