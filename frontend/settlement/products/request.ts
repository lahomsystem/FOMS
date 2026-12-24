/** 제품별 집계를 받아 오는 일. */

import type { ProductsData } from './model';

/** 받아 오지 못했을 때의 안내. 받은 자료를 그리다 멈춰도 같은 글을 쓴다. */
export const UNREACHABLE = '정산 서버에 연결하지 못했습니다. 네트워크를 확인한 뒤 다시 시도하세요.';

const FALLBACK_URL = '/api/settlement/products';
const RANGE_PATTERN = /^(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})$/;

export type Reply =
  | { ok: true; data: ProductsData }
  | { ok: false; denied: boolean; message: string };

interface Body { success?: unknown; data?: ProductsData; error?: unknown }

/** 셸이 적어 둔 조회 기간을 붙인 주소. 적힌 것이 없으면 서버 기본(이번 달)으로 묻는다. */
export function productsUrl(root: HTMLElement, shell: HTMLElement): string {
  const base = root.getAttribute('data-products-url') || FALLBACK_URL;
  const [, from, to] = RANGE_PATTERN.exec(shell.getAttribute('data-settlement-date-range') ?? '') ?? [];
  if (!from || !to) return base;
  const query = new URLSearchParams({ date_from: from, date_to: to });
  return `${base}${base.includes('?') ? '&' : '?'}${query.toString()}`;
}

function failureReason(response: Response, body: Body | null): string {
  if (body && body.error) return String(body.error);
  if (!response.ok) return `서버 응답 오류 (HTTP ${response.status})`;
  return '응답 형식이 올바르지 않습니다. 잠시 뒤 다시 시도하세요.';
}

/** 답을 늘 값으로 돌려준다. 연결이 끊겨도 던지지 않는다. */
export async function getProducts(url: string): Promise<Reply> {
  try {
    const response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const body = await (response.json() as Promise<Body | null>).catch(() => null);
    if (response.status === 403) return { ok: false, denied: true, message: '' };
    if (!response.ok || !body || body.success !== true || !body.data) {
      return { ok: false, denied: false, message: failureReason(response, body) };
    }
    return { ok: true, data: body.data };
  } catch {
    return { ok: false, denied: false, message: UNREACHABLE };
  }
}
