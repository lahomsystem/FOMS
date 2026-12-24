/** 수수료. 종류마다의 몫을 막대로 견주고, 아래에 한 건씩 적는다. */

import { make, withStyle } from '../lib/dom';
import { sumOf } from '../lib/money';
import { kindColor } from './colors';
import { ledgerFoot } from './ledger-foot';
import type { Amount, CommissionShare, Dashboard } from './model';
import { cardHead, emptyBox, note, signed } from './parts';
import type { Query } from './query';
import { ledgerTable } from './table';
import { isNumber, ratioText, UNKNOWN, wonText } from './text';

/** 가장 긴 막대의 폭(%). 옆에 적는 금액과 붙지 않게 조금 남긴다. */
const LONGEST = 92;

interface Share {
  name: string | null | undefined;
  amount: Amount;
  share: number | null | undefined;
  color: string;
}

function shareOf({ label, type, amount, share }: CommissionShare, index: number): Share {
  return { name: label || type, amount, share, color: kindColor(index) };
}

/** 막대 조각을 소리로 읽어 줄 글. 네이버가 종류를 주지 않았으면 이름 자리에 null 이 그대로 적힌다. */
const shareText = ({ name, share }: Share): string => `${name} ${ratioText(share)}`;

function shareBar(shares: readonly Share[]): HTMLElement {
  const bar = make('div', 's-ch-share', shares.map((item) => withStyle(
    make('span', 's-ch-share-seg', [make('span', 's-ch-sr', shareText(item))]),
    { '--s-ch-seg-pct': `${(Math.max(0, item.share || 0) * 100).toFixed(2)}%`, '--s-ch-seg-color': item.color },
  )));
  bar.setAttribute('role', 'img');
  bar.setAttribute('aria-label', shares.map(shareText).join(', '));
  return bar;
}

function rankLine({ name, amount, share, color }: Share, largest: number): HTMLElement {
  const ratio = largest > 0 ? Math.abs(amount || 0) / largest : 0;
  const bar = withStyle(make('div', 's-ch-rank-bar'), {
    '--s-ch-bar-pct': `${(ratio * LONGEST).toFixed(2)}%`, '--s-ch-bar-color': color,
  });
  return make('div', 's-ch-rank', [
    make('span', 's-ch-rank-lbl', name ?? ''), make('div', 's-ch-rank-track', [bar]),
    make('span', signed('s-ch-rank-val', amount), [
      wonText(amount), make('span', 's-ch-rank-share', ` · ${ratioText(share)}`),
    ]),
  ]);
}

/** 한도를 얼마나 썼는지. 한도를 모르면 0% 로 그리지 않고 없다고 적는다. */
function capMeter(name: string, amount: Amount, cap: Amount): HTMLElement {
  if (!isNumber(cap) || cap <= 0) {
    return make('div', 's-ch-meter-row', [
      make('div', 's-ch-meter-head', [make('span', '', name), make('b', 's-ch-meter-none', '상한 미설정')]),
      note('네이버가 이 가맹점에 매출 연동 수수료 상한을 주지 않았습니다.'),
    ]);
  }
  const percent = `${Math.max(0, Math.min(100, ((amount ?? 0) / cap) * 100)).toFixed(1)}%`;
  const fill = withStyle(make('div', 's-ch-meter-fill'), { '--s-ch-meter-pct': percent });
  const meter = make('div', 's-ch-meter', [fill]);
  meter.setAttribute('role', 'img');
  meter.setAttribute('aria-label', `${name} ${percent}`);
  const text = `${wonText(amount)} / ${wonText(cap)} (${percent})`;
  return make('div', 's-ch-meter-row', [
    make('div', 's-ch-meter-head', [make('span', '', name), make('b', '', text)]), meter,
  ]);
}

/** 한 건씩 적은 표. 다른 장부의 답이 실려 있으면 그리지 않는다. */
function details({ ledger, sync }: Dashboard, query: Query): HTMLElement[] {
  if (ledger.kind !== 'commission') return [];
  const table = ledger.rows.length ? ledgerTable('commission', ledger.rows)
    : emptyBox(sync, '이 조건에 맞는 수수료 상세가 없습니다 (0건).');
  return [table, ...ledgerFoot(query, ledger.pagination)];
}

export function commissionLedger(data: Dashboard, query: Query): HTMLElement[] {
  const { by_type: kinds = [], total, max_interlock: limit } = data.commission;
  const paid = sumOf(data.daily, (row) => row.pay_settle);
  const rate = paid ? ratioText(Math.abs((total ?? 0) / paid), 2) : UNKNOWN;
  const shares = kinds.map(shareOf);
  const largest = Math.max(0, ...shares.map(({ amount }) => Math.abs(amount || 0)));
  const graphs = shares.length
    ? [shareBar(shares), make('div', 's-ch-ranks', shares.map((item) => rankLine(item, largest)))]
    : [emptyBox(data.sync, '이 기간에 수수료 행이 없습니다 (0건).')];
  return [
    cardHead('수수료 구성', `기간 ${wonText(total)} · 결제 정산액 대비 ${rate}`), ...graphs,
    capMeter('매출 연동 수수료 상한', limit?.amount, limit?.cap),
    note('수수료·세액은 네이버가 계산한 값을 그대로 표시합니다. FOMS 가 다시 계산하지 않습니다.'),
    ...details(data, query),
  ];
}
