/** 제품별 집계를 받아 오는 일. */

import { getReply, OFFLINE, reasonOrStatus, withQuery } from '../lib/api';
import type { Envelope, Reply } from '../lib/api';
import { chosenRange } from '../lib/period-range';
import type { ProductsData } from './model';

const FALLBACK_URL = '/api/settlement/products';

/** 셸이 적어 둔 조회 기간을 붙인 주소. 적힌 것이 없으면 서버 기본(이번 달)으로 묻는다. */
export function productsUrl(root: HTMLElement, shell: HTMLElement): string {
  const base = root.getAttribute('data-products-url') || FALLBACK_URL;
  const range = chosenRange(shell);
  return range ? withQuery(base, { date_from: range.from, date_to: range.to }) : base;
}

function refusalText(response: Response, body: Envelope<unknown> | null): string {
  if (response.ok && !body?.error) return '응답 형식이 올바르지 않습니다. 잠시 뒤 다시 시도하세요.';
  return reasonOrStatus(body?.error, response);
}

export function getProducts(url: string): Promise<Reply<ProductsData>> {
  return getReply<ProductsData>(url, refusalText, OFFLINE);
}
