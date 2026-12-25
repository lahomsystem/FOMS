/** 자재 입력 창의 서버 부르기. */
import { reasonText } from '../../shell/api';
import { T } from '../lib/words';
import type { Material, OpenSheet, OrderSheets } from './types';

export type Answer<T> = { ok: true; data: Partial<T> } | { ok: false; status: number; error: string };

const MATERIALS = '/api/production/materials';
const ordersUrl = (oid: string): string => '/api/orders/' + encodeURIComponent(oid) + '/production/materials';

/** 연결이 끊겨도 던지지 않고 거절과 같은 꼴로 답한다. */
async function call<T>(url: string, method = 'GET', body?: unknown): Promise<Answer<T>> {
  let res: Response;
  try {
    res = await window.fetch(url, {
      method,
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    return { ok: false, status: 0, error: T('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.') };
  }
  const reply = (await res.json().catch(() => null)) as { success?: unknown; data?: Partial<T>; error?: unknown } | null;
  if (reply?.success) return { ok: true, data: reply.data || {} };
  return { ok: false, status: res.status, error: reasonText(reply?.error) || T('저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.') };
}

/** 자재 목록과 주문의 도면을 함께 받는다. 그사이 누가 자재를 끄거나 이름을 바꿨을 수 있어 목록도 늘 새로 받는다. */
export async function fetchSheets(ctx: OpenSheet): Promise<Answer<OrderSheets>> {
  const [list, sheets] = await Promise.all([call<{ materials: Material[] }>(MATERIALS), call<OrderSheets>(ordersUrl(ctx.oid))]);
  if (!list.ok) return list;
  if (sheets.ok) ctx.mats = list.data.materials || [];
  return sheets;
}

export function putSheet(oid: string, ident: string, body: object): Promise<Answer<OrderSheets>> {
  return call<OrderSheets>(ordersUrl(oid) + '/' + encodeURIComponent(ident), 'PUT', body);
}

/** 직접 적은 자재를 본사 목록에도 넣는다. */
export async function addToList(name: string, unit: string): Promise<Material | string> {
  const got = await call<{ material: Material }>(MATERIALS, 'POST', { name, category: 'ETC', unit });
  if (!got.ok) return got.error;
  return got.data.material ?? T('저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.');
}
