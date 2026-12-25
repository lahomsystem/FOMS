/** 서버가 준 제품별 집계를 카드들이 읽는 꼴로 정리한다. */

import { koreanToday } from '../lib/today';
import { num } from './format';

export type Basis = 'expected' | 'actual';
export type SortKey = Basis | 'orders';
export type TrendMode = Basis | 'both';

export const BRAND_KEY = 'lahom'; // noqa: FOMS1 — 서버 응답의 칸 이름
const CHANNEL_KEYS = ['general', BRAND_KEY, 'naver'] as const;
const COUNT_KEYS = [
  'expected', 'actual', 'expected_items', 'actual_items',
  'expected_orders', 'actual_orders', 'expected_raw', 'actual_raw',
] as const;
const CELL_KEYS = ['expected', 'actual', 'expected_items', 'actual_items'] as const;

/** 제품이 아닌 칸. 순위에서 빼고 '분류 밖' 묶음으로 내린다. */
const NOT_PRODUCT = new Set(['EXTRA', 'PLACEHOLDER', 'OTHER']);

/** 시리즈 색. 예상 매출이 큰 다섯 시리즈에 차례로 붙인다. dark 는 막대 위 글자를 진하게 적는 색이다. */
const SERIES_PALETTE = [
  { color: '#4a3aa7', dark: false }, { color: '#eda100', dark: true }, { color: '#1baf7a', dark: true },
  { color: '#e34948', dark: false }, { color: '#8a3b6b', dark: false },
] as const;
const OTHER_GROUP = { key: '__other', label: '기타 시리즈', color: '#8a94a3', dark: false };
const BASIC_COLOR = '#d3d9e2';

export type Amounts = Record<Basis, number>;
export type SeriesCell = Record<(typeof CELL_KEYS)[number], number>;
export type Entry = Record<(typeof COUNT_KEYS)[number], number>
  & Record<(typeof CHANNEL_KEYS)[number], Amounts>
  & { series: Map<string, SeriesCell> };

type RawEntry = Partial<Record<(typeof COUNT_KEYS)[number], unknown>>
  & Partial<Record<(typeof CHANNEL_KEYS)[number], Partial<Amounts>>>
  & { series?: Record<string, Partial<SeriesCell> | null> };

interface Named { code?: string; label?: string }

export interface ProductsData {
  range?: { date_from?: string; date_to?: string };
  families?: (Named | null)[];
  series?: (Named | null)[];
  period?: Record<string, RawEntry>;
  trend?: { months?: string[]; by_month?: Record<string, Record<string, Partial<Amounts>>> };
  selected_months?: string[];
  top_names?: Record<string, [unknown, unknown][]>;
  unmapped_top?: (unknown[] | null)[];
  coverage?: { items_total?: unknown; items_other?: unknown; revenue_other_share?: unknown };
  allocation_check?: { orders?: unknown; sum_shipping?: unknown; sum_raw_items?: unknown };
}

export interface Family { code: string; label: string; isProduct: boolean; sum: Entry }
export interface SeriesGroup { key: string; label: string; color: string; dark: boolean }

export interface Model {
  data: ProductsData;
  families: Family[];
  total: Entry;
  seriesLabels: Map<string, string>;
  seriesGroups: SeriesGroup[];
  groupOf: (series: string) => string;
  months: string[];
  today: string;
}

function emptyEntry(): Entry {
  const zero = (): Amounts => ({ expected: 0, actual: 0 });
  return {
    expected: 0, actual: 0, expected_items: 0, actual_items: 0,
    expected_orders: 0, actual_orders: 0, expected_raw: 0, actual_raw: 0,
    general: zero(), [BRAND_KEY]: zero(), naver: zero(), series: new Map(),
  };
}

function addSeries(target: Entry, source: NonNullable<RawEntry['series']>): void {
  for (const [code, raw] of Object.entries(source)) {
    const cell = target.series.get(code) ?? { expected: 0, actual: 0, expected_items: 0, actual_items: 0 };
    for (const key of CELL_KEYS) cell[key] += num(raw?.[key]);
    target.series.set(code, cell);
  }
}

/** 제품군 칸 하나를 더한다. 빠진 값은 0 으로 읽는다. */
function addInto(target: Entry, source: RawEntry | undefined): void {
  if (!source) return;
  for (const key of COUNT_KEYS) target[key] += num(source[key]);
  for (const channel of CHANNEL_KEYS) {
    target[channel].expected += num(source[channel]?.expected);
    target[channel].actual += num(source[channel]?.actual);
  }
  if (source.series && typeof source.series === 'object') addSeries(target, source.series);
}

/** 코드 → 이름. 서버가 준 차례를 지킨다. */
function labelsOf(list: readonly (Named | null)[]): Map<string, string> {
  const labels = new Map<string, string>();
  for (const item of list) {
    if (item?.code && !labels.has(item.code)) labels.set(item.code, item.label || item.code);
  }
  return labels;
}

/** 제품군 목록과 합계. 목록에 없는 코드가 집계에 있으면 코드를 이름으로 쓴다. */
function familiesOf(data: ProductsData, total: Entry): Family[] {
  const period = data.period ?? {};
  const labels = labelsOf(data.families ?? []);
  for (const code of Object.keys(period)) if (!labels.has(code)) labels.set(code, code);
  return Array.from(labels, ([code, label]) => {
    const sum = emptyEntry();
    addInto(sum, period[code]);
    addInto(total, period[code]);
    return { code, label, isProduct: !NOT_PRODUCT.has(code), sum };
  });
}

/** 시리즈마다의 예상 매출. 이름이 없는 시리즈 코드는 코드를 이름으로 적어 둔다. */
function seriesTotals(families: readonly Family[], labels: Map<string, string>): Map<string, number> {
  const totals = new Map<string, number>();
  for (const family of families) {
    for (const [code, cell] of family.sum.series) {
      totals.set(code, (totals.get(code) ?? 0) + cell.expected);
      if (!labels.has(code)) labels.set(code, code);
    }
  }
  return totals;
}

/** 매출 상위 다섯 시리즈 · 나머지 · 기본 순서의 색 묶음. */
function groupSeries(totals: Map<string, number>, labels: Map<string, string>) {
  const amount = (code: string): number => totals.get(code) ?? 0;
  const top = Array.from(totals.keys())
    .filter((code) => code !== 'BASIC' && amount(code) > 0)
    .sort((a, b) => amount(b) - amount(a))
    .slice(0, SERIES_PALETTE.length);
  const groups: SeriesGroup[] = SERIES_PALETTE.slice(0, top.length).map((paint, index) => {
    const key = top[index] ?? '';
    return { key, label: labels.get(key) ?? key, ...paint };
  });
  if (Array.from(totals.keys()).some((code) => code !== 'BASIC' && !top.includes(code))) groups.push(OTHER_GROUP);
  groups.push({ key: 'BASIC', label: labels.get('BASIC') || '기본', color: BASIC_COLOR, dark: true });
  const groupOf = (code: string): string => (code === 'BASIC' || top.includes(code) ? code : OTHER_GROUP.key);
  return { seriesGroups: groups, groupOf };
}

export function buildModel(data: ProductsData): Model {
  const total = emptyEntry();
  const families = familiesOf(data, total);
  const seriesLabels = labelsOf(data.series ?? []);
  const grouped = groupSeries(seriesTotals(families, seriesLabels), seriesLabels);
  return {
    data, families, total, seriesLabels, ...grouped,
    months: (data.trend?.months ?? []).slice().sort(),
    today: koreanToday(),
  };
}
