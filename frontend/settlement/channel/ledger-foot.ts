/** 장부 표 아래의 건수 줄과 쪽 단추. */

import { make } from '../lib/dom';
import { formatCount } from '../lib/money';
import type { Pagination } from './model';
import { PER_PAGE } from './query';
import type { Query } from './query';

/** 지금 쪽의 양옆으로 보일 쪽 수. */
const NEARBY = 2;

function pageButton(text: string, page: number): HTMLButtonElement {
  const button = make('button', 's-ch-page', text);
  button.type = 'button';
  button.setAttribute('data-settlement-ch-page', String(page));
  return button;
}

function arrow(text: string, page: number, disabled: boolean): HTMLButtonElement {
  const button = pageButton(text, page);
  button.disabled = disabled;
  return button;
}

/** 처음 · 끝 · 지금 쪽 둘레만 보이고, 건너뛴 자리에는 … 를 넣는다. */
function pager({ page: current, pages }: Pagination): HTMLElement {
  const bar = make('div', 's-ch-pager');
  if (pages <= 1) return bar;
  bar.append(arrow('◂', current - 1, current <= 1));
  let last = 0;
  for (let page = 1; page <= pages; page += 1) {
    if (page !== 1 && page !== pages && Math.abs(page - current) > NEARBY) continue;
    if (page - last > 1) bar.append(make('span', 's-ch-page-gap', '…'));
    const button = pageButton(String(page), page);
    if (page === current) button.setAttribute('aria-current', 'page');
    bar.append(button);
    last = page;
  }
  bar.append(arrow('▸', current + 1, current >= pages));
  return bar;
}

export function ledgerFoot({ type, search }: Query, pagination: Pagination): HTMLElement[] {
  const foot = make('div', 's-ch-foot', [
    make('span', '', `총 ${formatCount(pagination.total)}건`), make('span', '', `${PER_PAGE}건 / 페이지`),
  ]);
  if (type) foot.append(make('span', '', '유형 필터 적용 중'));
  if (search) foot.append(make('span', '', `검색어 "${search}"`));
  foot.append(make('span', 's-ch-note', '음수는 취소·환급입니다. 절대값으로 바꾸지 않습니다.'));
  return [foot, pager(pagination)];
}
