/** 목록 둘레의 요약을 그린다. 위 숫자 칸 · 경과일 막대 · 아래 합계 · 쪽 번호 · 구간 해제 칩. */

import { find, make, setHidden, withStyle } from '../lib/dom';
import { formatCount, formatMan, toMan } from '../lib/money';
import type { Bucket, RowsData, Totals } from './model';
import { part } from './view';

const BAR_MAX_PCT = 72;
/** 지금 쪽 앞뒤로 보여 줄 쪽 번호 수. */
const PAGER_WINDOW = 2;

interface Kpi {
  key: string;
  label: string;
  value: string;
  unit: string;
  sub: string;
  warn?: boolean;
}

function kpiSpecs(totals: Totals): Kpi[] {
  return [
    {
      key: 'receivable_count', label: '미수 건수', unit: '건',
      value: formatCount(totals.receivable_count), warn: (totals.receivable_count || 0) > 0,
      sub: '잔금 입금 미확인 · 현재 필터 기준',
    },
    {
      key: 'balance', label: '미수 잔금 합', unit: '원', value: formatMan(toMan(totals.balance)),
      sub: '잔금 = 출고가 − 예약금 (0 미만은 과입금으로 분리)',
    },
    {
      key: 'overpaid', label: '과입금 합', unit: '원', value: formatMan(toMan(totals.overpaid)),
      sub: (totals.overpaid || 0) > 0 ? '예약금이 출고가를 넘은 금액 — 환급 대상' : '환급 대상 없음',
    },
    {
      key: 'unknown_completion', label: '완료일 미상', unit: '건',
      value: formatCount(totals.unknown_completion_count),
      sub: '경과일을 셀 수 없어 aging 구간 밖입니다 · 기간을 고르면 목록에서 빠집니다',
    },
  ];
}

export function renderKpis(root: HTMLElement, totals: Totals): void {
  part(root, 'kpis')?.replaceChildren(...kpiSpecs(totals).map((spec) => {
    const value = make('div', 's-ops-kpi-v', spec.value);
    value.append(make('i', '', spec.unit));
    const tile = make('div', spec.warn ? 's-ops-kpi s-ops-kpi--warn' : 's-ops-kpi', [
      make('div', 's-ops-kpi-k', spec.label), value, make('div', 's-ops-kpi-sub', spec.sub),
    ]);
    tile.setAttribute('data-settlement-ops-kpi', spec.key);
    return tile;
  }));
}

function agingRow(bucket: Bucket, index: number, max: number, selected: boolean): HTMLButtonElement {
  const track = make('div', 's-ops-aging-track');
  const amount = bucket.amount || 0;
  if (amount > 0) {
    track.append(withStyle(make('span', 's-ops-aging-bar'), {
      '--s-ops-bar-pct': `${(amount / max * BAR_MAX_PCT).toFixed(2)}%`,
      '--s-ops-bar-color': `var(--s-ops-ramp-${index + 1})`,
    }));
  }
  const value = make('span', 's-ops-aging-val', `${formatMan(toMan(bucket.amount))}원 `);
  value.append(make('small', '', `· ${formatCount(bucket.count)}건`));
  track.append(value);
  const row = make('button', 's-ops-aging-row', [make('span', 's-ops-aging-lbl', bucket.label), track]);
  row.type = 'button';
  row.setAttribute('data-settlement-ops-bucket', bucket.code);
  row.setAttribute('aria-pressed', String(selected));
  return row;
}

/** 경과일 구간 막대. 미수가 한 건도 없으면 막대 대신 안내 글을 보인다. */
export function renderAging(root: HTMLElement, buckets: readonly Bucket[], selected: string): void {
  const host = part(root, 'aging');
  if (!host) return;
  host.replaceChildren();
  const total = buckets.reduce((sum, bucket) => sum + (bucket.count || 0), 0);
  setHidden(find(root, '[data-settlement-ops-empty="aging"]'), total > 0);
  host.classList.toggle('s-ops-aging--has-sel', !!selected);
  if (!total) return;
  const max = Math.max(...buckets.map((bucket) => bucket.amount || 0), 1);
  host.append(...buckets.map((bucket, index) => agingRow(bucket, index, max, selected === bucket.code)));
}

export function renderFoot(root: HTMLElement, data: RowsData): void {
  const totals = data.totals || {};
  const from = ((data.page || 1) - 1) * (data.per_page || 0) + 1;
  const to = Math.min((data.page || 1) * (data.per_page || 0), data.total_count || 0);
  const parts: [string, string][] = [
    ['조건 전체', `${formatCount(data.total_count)}건`],
    ['현재 페이지', `${data.total_count ? `${formatCount(from)}–${formatCount(to)}` : '0'}번째`],
    ['미수(조건 전체)', `${formatCount(totals.receivable_count)}건 · ${formatMan(toMan(totals.balance))}원`],
  ];
  if ((totals.overpaid || 0) > 0) parts.push(['과입금(조건 전체)', `${formatMan(toMan(totals.overpaid))}원`]);
  part(root, 'foot')?.replaceChildren(...parts.map(([label, value]) => {
    const item = make('span', '', `${label} `);
    item.append(make('b', '', value));
    return item;
  }));
}

/** 쪽 번호 단추 하나. 누를 수 없는 단추에는 갈 쪽을 적지 않는다. */
function pageButton(
  label: string,
  page: number,
  aria: string,
  state: { current?: boolean; disabled?: boolean } = {},
): HTMLButtonElement {
  const button = make('button', 's-ops-page', label);
  button.type = 'button';
  if (state.current) button.setAttribute('aria-current', 'page');
  if (state.disabled) button.disabled = true;
  else button.setAttribute('data-settlement-ops-page', String(page));
  button.setAttribute('aria-label', aria);
  return button;
}

/** 첫 쪽 · 끝 쪽 · 지금 쪽 앞뒤만 내고, 건너뛴 자리에는 … 를 둔다. */
function pageNumbers(page: number, total: number): HTMLElement[] {
  const nodes: HTMLElement[] = [];
  let previous = 0;
  for (let number = 1; number <= total; number += 1) {
    if (number !== 1 && number !== total && Math.abs(number - page) > PAGER_WINDOW) continue;
    if (previous && number - previous > 1) nodes.push(make('span', 's-ops-page-gap', '…'));
    nodes.push(pageButton(String(number), number, `${number}페이지`, { current: number === page }));
    previous = number;
  }
  return nodes;
}

export function renderPager(root: HTMLElement, data: RowsData): void {
  const pager = part(root, 'pager');
  if (!pager) return;
  pager.replaceChildren();
  const total = data.total_pages || 1;
  const page = data.page || 1;
  if (total <= 1) return;
  pager.append(
    pageButton('‹ 이전', page - 1, '이전 페이지', { disabled: page <= 1 }),
    ...pageNumbers(page, total),
    pageButton('다음 ›', page + 1, '다음 페이지', { disabled: page >= total }),
  );
}

/** 막대로 건 구간을 거름 줄에 해제 칩으로 다시 보여 준다. */
export function renderBucketChip(root: HTMLElement, data: RowsData, selected: string): void {
  const slot = part(root, 'bucket-chip');
  if (!slot) return;
  slot.replaceChildren();
  if (!selected) return;
  const match = (data.aging_options || []).find((option) => option.code === selected);
  const chip = make('button', 's-ops-chip--clear', `경과 ${match ? match.label : selected} ✕`);
  chip.type = 'button';
  chip.setAttribute('data-settlement-ops-bucket-clear', '1');
  slot.append(chip);
}
