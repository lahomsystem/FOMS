/** 태블릿을 가로로 든 화면. 옛 화면과 새 화면에 같은 손놀림을 하고 화면 전체를 견준다. */
import { afterAll, expect, it } from 'vitest';
import { click, type Page, type } from '../twin/page';
import { both, closet, openPair, perMeter, press, resize, useFreshPages } from '../twin/whole';

const lie = (page: Page): void => {
  Object.defineProperty(page.window.navigator, 'maxTouchPoints', { value: 5, configurable: true });
  resize(page, 1280, 800);
};
const stand = (page: Page): void => resize(page, 800, 1280);
type Pair = Awaited<ReturnType<typeof openPair>>;

async function openTablet(more?: Parameters<typeof openPair>[0]): Promise<Pair> {
  const pair = await openPair(more);
  await both(pair, lie);
  expect(pair.fresh.document.body.classList.contains('wdc-tablet-v2')).toBe(true);
  return pair;
}

/** 사람 손처럼 두 화면을 차례로 누르고 적는다. */
function hand(pair: Pair): { tap(selector: string, index?: number): Promise<void>; write(selector: string, value: string): Promise<void> } {
  return {
    tap: (selector, index = 0) => both(pair, (page) => press(page, selector, index)),
    write: (selector, value) => both(pair, (page) => type(page, selector, value)),
  };
}

useFreshPages();
const touch = Object.getOwnPropertyDescriptor(window.navigator, 'maxTouchPoints');
afterAll(() => {
  if (touch) Object.defineProperty(window.navigator, 'maxTouchPoints', touch);
});

it('눕히면 갈아입고, 세우면 모두 제자리로 돌아온다', async () => {
  const pair = await openTablet();
  await both(pair, (page) => type(page, '.wdc2-win', '1200'));
  await both(pair, stand);
  expect(pair.fresh.document.body.classList.contains('wdc-tablet-v2')).toBe(false);
  await both(pair, (page) => click(page, '#addBaseComponentBtn'));
  await both(pair, (page) => resize(page, 1280, 800));
});

it('구성품 줄: 제품을 고르고, 가로와 추가금을 적는다', async () => {
  const { tap, write } = hand(await openTablet());
  await tap('.wdc2-prodbtn');
  await tap('.wdc2-sheetpicker__close');
  await tap('.wdc2-prodbtn');
  await tap('.wdc2-sheetpicker-backdrop');
  await tap('.wdc2-prodbtn');
  await tap('.wdc2-psheet__grid .wdc2-sheetpicker__opt', 2);
  await write('.wdc2-win', '1200+1200');
  await write('.wdc2-win', '가나다');
  await write('.wdc2-win', '2400');
  await tap('.wdc2-prodbtn');
  await tap('.wdc2-psheet__grid .wdc2-sheetpicker__opt', 5);
  await tap('.wdc2-addfee__btn');
  await write('.wdc2-subfee__nm', '<b>사다리차</b>');
  await write('.wdc2-subfee__amt', '120000');
  await tap('.wdc2-addfee__btn');
  await tap('.wdc2-subfee__x');
  await tap('[data-add="base"]');
  await tap('.wdc2-del', 0);
  await tap('.wdc2-del', 0);
});

it('구성품 줄: 방식을 바꾼다', async () => {
  const pair = await openTablet();
  const { tap, write } = hand(pair);
  await tap('[data-add="mine"]');
  await write('.wdc2-dname', '현장 "맞춤"');
  await write('.wdc2-dinput', '187000');
  await write('.wdc2-brow-wrap:nth-child(2) .wdc2-win', '900');
  await tap('.wdc2-ddrop');
  await tap('.wdc2-sheetpicker__opt', 1);
  await write('.wdc2-dinput', '330000');
  await tap('.wdc2-ddrop');
  await tap('.wdc2-sheetpicker__opt', 0);
  await write('.wdc2-brow-wrap:nth-child(2) .wdc2-modesel__select', 'direct');
  await write('.wdc2-directcell__nm', '철거');
  await write('.wdc2-directcell__amt', '50000');
  await tap('.is-direct .wdc2-addfee__btn');
  await write('.is-direct .wdc2-subfee__amt', '7000');
  await write('.wdc2-brow-wrap:nth-child(2) .wdc2-modesel__select', 'select');
  await tap('.wdc2-prodbtn');
  await tap('.wdc2-psheet__tab', 1);
  await write('.wdc2-modesel__select', 'select');
  await tap('.wdc2-prodbtn');
  await tap('.wdc2-psheet__tab', 2);
  await tap('.wdc2-psheet__addbtn');
  await tap('.wdc2-psheet__tab', 0);
  await tap('.wdc2-psheet__tab', 2);
  await both(pair, (page) => {
    type(page, '.wdc2-psheet__in', '보양');
    type(page, '.wdc2-psheet__in[inputmode]', '30,000원');
  });
  await tap('.wdc2-psheet__addbtn');
});

it('옵션과 비고 줄', async () => {
  const { tap, write } = hand(await openTablet());
  await tap('[data-add="opt"]');
  await tap('.wd-madd-opt__cb');
  await tap('.wd-madd-btn--primary');
  await tap('.wdc2-orow .wdc2-optbtn');
  await tap('.wdc2-sheetpicker__opt', 1);
  await write('.wdc2-oamt', '99000');
  await tap('.wdc2-orow .wdc2-obadge');
  await write('.wdc2-orow .wdc2-optname', '조명 & 거울');
  await tap('.wdc2-orow .wdc2-obadge');
  await tap('.wdc2-orow .wdc2-del');
  await tap('[data-add="note"]');
  await tap('.wd-madd-opt__cb');
  await tap('.wd-madd-btn--primary');
  await tap('.wdc2-nrow .wdc2-optbtn');
  await tap('.wdc2-sheetpicker__opt');
  await tap('.wdc2-nrow .wdc2-obadge');
  await write('.wdc2-nrow .wdc2-optname', '계단 있음');
  await tap('[data-add="note"]');
  await tap('.wd-madd-btn--ghost');
  await tap('.wdc2-nrow .wdc2-del');
});

it('할인과 배송비를 적고, 견적을 담고 고치고 저장한다', async () => {
  const pair = await openTablet();
  const { tap, write } = hand(pair);
  await tap('[data-add-estimate]');
  await tap('[data-save]');
  const fill = (page: Page, product: string, width: string): void => {
    type(page, '.base-product-select', product);
    type(page, '.wdc2-win', width);
  };
  await write('#customerName', '홍길동');
  await both(pair, (page) => fill(page, closet, '2400'));
  await write('#globalCouponValue', '20,000');
  await write('#shippingCost', '30000');
  await both(pair, (page) => click(page, '#shippingIncluded'));
  await tap('[data-add-estimate]');
  await both(pair, (page) => fill(page, perMeter, '3100'));
  await tap('[data-add="opt"]');
  await tap('.wd-madd-opt__cb');
  await tap('.wd-madd-btn--primary');
  await tap('[data-add="note"]');
  await tap('.wd-madd-opt__cb');
  await tap('.wd-madd-btn--primary');
  await tap('[data-add="mine"]');
  await tap('[data-add-estimate]');
  await both(pair, (page) => click(page, '#wdUnitPriceMetaToggle'));
  await both(pair, (page) => click(page, '#wdUnitPriceMetaToggle'));
  await tap('.wdc2-qcard__act', 2);
  await tap('[data-add-estimate]');
  await tap('.wdc2-qcard__pen', 1);
  await tap('.wdc2-qcard__act--danger', 0);
  await both(pair, (page) => press(page, '[data-save]'), 4000);
});

it('저장된 견적 서랍을 열어 불러오고, 새 견적으로 되돌린다', async () => {
  const pair = await openTablet();
  const { tap } = hand(pair);
  await tap('[data-reset]');
  await tap('.wdc2-topbar__search');
  await tap('.wdc2-topbar__search');
  await tap('.wdc2-topbar__search');
  await tap('.wdc2-saved-overlay__close');
  await tap('.wdc2-topbar__search');
  await tap('.load-estimate-btn');
  await tap('.wdc2-saved-backdrop');
  await tap('[data-reset]');
  await tap('.wdc2-topbar__search');
  await both(pair, stand);
});
