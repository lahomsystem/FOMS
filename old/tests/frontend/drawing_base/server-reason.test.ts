/** 서버 오류의 까닭은 글이 아니라 묶음(`{ code, message }`)으로 온다. 옛 화면은 `[object Object]` 를 보였고 새 화면은 글을 보인다. */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { json, startServer } from '../support/server';

const REASON = { code: 'INTERNAL', message: '잠시 뒤 다시 해 주세요' };
const URL_7 = '/api/orders/7/items/item-a/cancel';

describe('묶음으로 온 까닭', () => {
  beforeEach(() => { vi.resetModules(); });

  it('제품 취소 · 도면 빼기는 묶음 안의 글을 돌려준다', async () => {
    startServer().on(`POST ${URL_7}`, () => json({ success: false, error: REASON }, 500));
    const { changeOrder } = await import('../../../frontend/drawing_base/items/change-order');
    expect(await changeOrder(URL_7, {}, '', 'cancel')).toBe(REASON.message);
  });

  it('공장 옮기기는 묶음 안의 글을 돌려준다', async () => {
    startServer().on('POST /api/orders/7/drawing/sheet-factory', () => json({ success: false, error: REASON }, 500));
    const { post } = await import('../../../frontend/drawing_base/fix/sheet-factory');
    expect(await post(7, [])).toMatchObject({ ok: false, message: REASON.message });
  });

  it('고객에게 보내기 창들은 묶음 안의 글을 적고, 비었으면 상태 번호를 적는다', async () => {
    const { reasonOf } = await import('../../../frontend/drawing_base/customer/dom');
    expect(reasonOf({ status: 500, data: { error: REASON } as never, thrown: false })).toBe(REASON.message);
    expect(reasonOf({ status: 500, data: null, thrown: false })).toBe('HTTP 500');
  });
});
