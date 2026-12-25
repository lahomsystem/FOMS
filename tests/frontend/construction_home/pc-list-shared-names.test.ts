/** 주문 상세 묶음이 같은 이름을 쓸 때 누가 상세와 첨부 창을 그리는지 옛 화면과 견준다. */
import { describe, expect, it } from 'vitest';
import { json } from '../support/server';
import { answered, only, onlyNew, same, urls } from './pc-list-screen';
import type { Screen, Setting } from './pc-list-screen';

type Name = 'loadOrderDetail' | 'openAttachmentsPreview';
type Opener = (orderId: number) => unknown;

const DETAIL = '/api/orders/7/detail-payload';
const FILES = '/api/orders/7/attachments';
const BUTTON = '.erp-btn-attachments-preview[data-order-id="7"]';
const SERVER: Setting = { replies: { [`GET ${DETAIL}`]: () => json({ success: true, structured_data: {} }), [`GET ${FILES}`]: () => json({ success: true, attachments: [] }) } };
const page = window as unknown as Partial<Record<Name, Opener>>;

/** 주문 상세 묶음이 실려 두 이름을 가져간 것처럼 한다. */
function orderBundleArrives({ did }: Screen): void {
  page.loadOrderDetail = (orderId) => { did.push(['주문 묶음 상세', orderId]); };
  page.openAttachmentsPreview = (orderId) => { did.push(['주문 묶음 첨부', orderId]); };
}

describe('주문 상세 묶음과 함께 쓰는 이름', () => {
  it('주소로 바로 열면 나중에 실린 주문 묶음이 그린다', async () => {
    const did = await same(SERVER, async (screen) => {
      orderBundleArrives(screen);
      await screen.unfold(7);
      await screen.press(BUTTON);
    });
    expect(only(did, '주문 묶음 상세')).toEqual([[7]]);
    expect(only(did, '주문 묶음 첨부')).toEqual([[7]]);
    expect(urls(did)).toEqual([]);
  });

  it('셸로 다시 오면 이 화면이 그린다', async () => {
    const did = await same({ ...SERVER, without: ['badge'] }, async (screen) => {
      orderBundleArrives(screen);
      await screen.comeBack();
      await screen.unfold(7);
      await screen.press(BUTTON);
    });
    expect(only(did, '주문 묶음 상세')).toEqual([]);
    expect(urls(did)).toContain(DETAIL);
  });

  it('주문 묶음이 이름으로 불러도 이 화면의 상세가 그려진다', async () => {
    const did = await same(SERVER, async () => {
      page.loadOrderDetail?.(7);
      await answered();
    });
    expect(urls(did)).toContain(DETAIL);
  });

  // 옛 화면은 떠난 뒤에도 이름을 붙들어, 주문 화면의 상세를 시공 모양으로 그렸다.
  it('두 번 드나들어도 떠나면 앞 주인에게 돌려준다', async () => {
    const theirs: Opener = () => undefined;
    let left: unknown;
    await onlyNew({ ...SERVER, before: () => { page.loadOrderDetail = theirs; } }, async (screen) => {
      await screen.comeBack();
      expect(page.loadOrderDetail).not.toBe(theirs);
      screen.leave();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      left = [page.loadOrderDetail, page.openAttachmentsPreview];
    });
    expect(left).toEqual([theirs, undefined]);
  });

  it('떠나는 사이 다른 묶음이 가져간 이름은 건드리지 않는다', async () => {
    let kept: unknown;
    let theirs: unknown;
    await onlyNew(SERVER, (screen) => {
      orderBundleArrives(screen);
      theirs = page.loadOrderDetail;
      screen.leave();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      kept = page.loadOrderDetail;
    });
    expect(kept).toBe(theirs);
  });
});
