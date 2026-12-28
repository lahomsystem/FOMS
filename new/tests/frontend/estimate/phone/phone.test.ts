/** 휴대폰 화면. 옛 화면과 새 화면에 같은 손놀림을 하고 화면 전체를 견준다. */
import { expect, it } from 'vitest';
import { setEditorBox } from '../../../../frontend/estimate/phone/editor';
import { buildSavedSheet } from '../../../../frontend/estimate/phone/saved-sheet';
import { click, type Page, type } from '../twin/page';
import { both, closet, openPair, perMeter, press, resize, say, useFreshPages } from '../twin/whole';

const narrow = (page: Page): void => resize(page, 390, 844);

useFreshPages();

it('넓은 화면에서는 그대로 두고, 좁아지면 갈아입고, 다시 넓어져도 되돌리지 않는다', async () => {
  const pair = await openPair();
  await both(pair, () => {});
  expect(pair.fresh.document.querySelector('.wd-mhead')).toBeNull();
  await both(pair, narrow);
  expect(pair.fresh.document.querySelector('.wd-mhead')).not.toBeNull();
  await both(pair, (page) => resize(page, 1200, 800));
  await both(pair, narrow);
});

it('처음부터 좁은 화면으로 열어도 같다', async () => {
  resize({ window } as Page, 390, 844);
  const pair = await openPair();
  await both(pair, () => {});
  expect(pair.fresh.document.querySelector('[data-esec-badge="base"]')?.textContent).toBe('0개');
  await both(pair, (page) => type(page, '.base-product-select', closet));
  await both(pair, (page) => type(page, '.base-width-input', '2400'));
});

it('구성품 줄: 고르고 · 방식을 바꾸고 · 더하고 · 접었다 편다', async () => {
  const pair = await openPair();
  await both(pair, narrow);
  await both(pair, (page) => type(page, '.base-product-select', closet));
  await both(pair, (page) => type(page, '.base-width-input', '1200+1200'));
  await both(pair, (page) => type(page, '.base-width-input', '가나다'));
  await both(pair, (page) => type(page, '.base-product-select', perMeter));
  await both(pair, (page) => type(page, '.base-width-input', '2400'));
  await both(pair, (page) => click(page, '.wd-bc-summary'));
  await both(pair, (page) => click(page, '#addBaseComponentBtn'));
  await both(pair, (page) => press(page, '.base-mode-btn[data-mode="manual"]', 1));
  await both(pair, (page) => press(page, '.wd-bc-summary', 1));
  await both(pair, (page) => {
    type(page, '.base-component-row:nth-child(2) .base-manual-price30', '187000');
    type(page, '.base-component-row:nth-child(2) .base-width-input', '900');
  });
  await both(pair, (page) => type(page, '.base-component-row:nth-child(2) .base-manual-pricing-type', '1m'));
  await both(pair, (page) => type(page, '.base-component-row:nth-child(2) .base-manual-price1m', '330000'));
  await both(pair, (page) => type(page, '.base-component-row:nth-child(2) .base-manual-name', '현장 "맞춤"'));
  await both(pair, (page) => press(page, '.base-mode-btn[data-mode="direct"]', 1));
  await both(pair, (page) => press(page, '.base-add-fee-btn', 1));
  await both(pair, (page) => {
    type(page, '.base-additional-fee-name', '<b>사다리차</b>');
    type(page, '.base-additional-fee-amount', '120000');
  });
  await both(pair, (page) => press(page, '.base-remove-btn', 0));
});

it('옵션과 비고: 불러오기와 직접을 바꾸고, 비고를 편다', async () => {
  const pair = await openPair();
  await both(pair, narrow);
  await both(pair, (page) => click(page, '#addOptionBtn'));
  await both(pair, (page) => click(page, '.wd-madd-btn--ghost'));
  await both(pair, (page) => press(page, '#notesContainer .wd-seg__btn', 1));
  await both(pair, (page) => type(page, '.note-input', '계단 있음'));
  await both(pair, (page) => press(page, '#notesContainer .wd-seg__btn', 1));
  await both(pair, (page) => press(page, '#notesContainer .wd-seg__btn', 0));
  await both(pair, (page) => click(page, '.wd-esec--collapsible .wd-esec__head'));
  await both(pair, (page) => say(page, '.wd-esec--collapsible .wd-esec__head', 'keydown', 'Enter'));
  await both(pair, (page) => say(page, '.wd-esec--collapsible .wd-esec__head', 'keydown', 'a'));
});

it('고르기 칸을 누르면 아래에서 창이 올라온다', async () => {
  const pair = await openPair();
  await both(pair, narrow);
  await both(pair, (page) => say(page, '.base-mode-select', 'mousedown'));
  await both(pair, (page) => say(page, '.base-product-select', 'mousedown'));
  await both(pair, (page) => press(page, '.wd-selsheet__opt', 3));
  await both(pair, (page) => say(page, '.base-product-select', 'keydown', 'Enter'));
  await both(pair, (page) => press(page, '.wd-selsheet__opt', 3));
  await both(pair, (page) => say(page, '.note-select', 'mousedown'));
  await both(pair, (page) => click(page, '[data-wd-selclose]'));
  await both(pair, (page) => say(page, '.note-select', 'keydown', ' '));
  await both(pair, (page) => click(page, '.wd-selsheet-backdrop'));
});

it.each([true, false])('담은 견적을 고친다(물음에 %j)', async (confirm) => {
  const pair = await openPair({ confirm });
  await both(pair, narrow);
  const write = (page: Page, width: string): void => {
    type(page, '#customerName', '홍길동');
    type(page, '.base-product-select', closet);
    type(page, '.base-width-input', width);
  };
  await both(pair, (page) => click(page, '[data-wd-new]'));
  await both(pair, (page) => write(page, '2400'));
  await both(pair, (page) => click(page, '[data-wd-edone]'));
  await both(pair, (page) => click(page, '[data-wd-new]'));
  await both(pair, (page) => write(page, '1200'));
  await both(pair, (page) => click(page, '[data-wd-edone]'));
  await both(pair, (page) => press(page, '.card[data-estimate-id] .card-body', 1));
  await both(pair, (page) => press(page, '.card[data-estimate-id] .card-body', 0));
  await both(pair, (page) => type(page, '.base-width-input', '3000'));
  await both(pair, (page) => click(page, '[data-wd-edone]'));
  await both(pair, (page) => press(page, '.card[data-estimate-id] .card-body', 0));
  await both(pair, (page) => click(page, '[data-wd-eclose]'));
  await both(pair, (page) => press(page, '.delete-estimate-btn[data-estimate-id]', 0));
  await both(pair, (page) => click(page, '[data-wd-save]'), 4000);
});

it.each([true, false])('저장된 견적 창에서 불러온다(물음에 %j)', async (confirm) => {
  const pair = await openPair({ confirm });
  await both(pair, narrow);
  await both(pair, (page) => click(page, '[data-wd-saved]'));
  await both(pair, (page) => click(page, '[data-wd-close]'));
  await both(pair, (page) => click(page, '[data-wd-saved]'));
  await both(pair, (page) => click(page, '.wd-msheet-backdrop'));
  await both(pair, (page) => click(page, '[data-wd-saved]'));
  await both(pair, (page) => click(page, '.load-estimate-btn'));
  expect(pair.fresh.document.querySelector<HTMLElement>('.wd-msheet')!.hidden).toBe(confirm);
});

// 옛 화면은 이 틈에 부르면 앞 견적의 쿠폰과 배송비가 남는다. 그래서 견주지 않고 새 화면만 본다.
it('편집 상자가 닫히는 사이에 견적을 불러오면 상자부터 제자리에 둔다', () => {
  document.body.innerHTML = `<div class="wd-master"><div class="wd-cart-head"></div></div><input id="customerName">
    <div class="saved-estimates-sidebar"><div class="saved-estimate-row"><b class="saved-estimate-customer-name">홍길동</b><button class="load-estimate-btn"></button></div></div>`;
  const box = document.createElement('div');
  setEditorBox(box);
  buildSavedSheet();
  let isBack = false;
  const load = document.querySelector<HTMLElement>('.load-estimate-btn')!;
  load.addEventListener('click', () => { isBack = document.body.contains(box); });
  load.click();
  expect(isBack).toBe(true);
});
