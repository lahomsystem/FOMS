/** 휴대폰에서 보는 제품 설정을 옛 화면과 새 화면에 똑같이 시켜 견준다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { NOTES, OPTIONS, PRODUCTS } from './samples';
import { openTwin, press, type Side } from './twin';

const FULL = { products: PRODUCTS, categories: OPTIONS, notes: NOTES, phone: true };
const nth = (side: Side, selector: string, index: number): void => side.document.querySelectorAll<HTMLElement>(selector)[index]!.click();

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  for (const name of ['log', 'warn', 'error'] as const) vi.spyOn(console, name).mockImplementation(() => undefined);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it('탭을 바꾸고, 다시 열면 보던 탭이 뜬다', async () => {
  const { both, old, fresh } = await openTwin(FULL);
  expect(fresh.document.querySelectorAll('.wdps-card')).toHaveLength(3);
  for (const key of ['option', 'note', 'product', 'note']) {
    await both((side) => press(side, `[data-ps-tab="${key}"]`));
    expect(fresh.window.sessionStorage.getItem('wdpsMobileTab')).toBe(key);
    expect(old.window.sessionStorage.getItem('wdpsMobileTab')).toBe(key);
  }
});

it.each(['product', 'option', 'note'])('%s 탭에서 더하기를 누르면 빈 입력 창이 열리고, 바깥과 닫기로 닫힌다', async (key) => {
  const { both, wait, old, fresh } = await openTwin(FULL);
  await both((side) => press(side, `[data-ps-tab="${key}"]`));
  await both((side) => press(side, '[data-ps-add]'));
  expect(fresh.document.body.classList.contains('wdps-sheet-open')).toBe(true);
  await wait(60);
  expect(fresh.document.activeElement?.id).toBeTruthy();
  expect(fresh.document.activeElement?.id).toBe(old.document.activeElement?.id);
  await both((side) => press(side, `[data-ps-backdrop="${key}"]`));
  await both((side) => press(side, '[data-ps-add]'));
  await both((side) => press(side, `[data-ps-sheet="${key}"] [data-ps-sheet-close]`));
  expect(fresh.document.body.classList.contains('wdps-sheet-open')).toBe(false);
});

it.each([
  ['product', 3, ['productId', 'productName']],
  ['option', 3, ['additionalOptionId', 'additionalOptionName']],
  ['note', 5, ['notesCategoryId', 'notesOptionName']],
] as const)('%s 카드의 연필은 제 줄의 값을 채우고, 휴지통은 제 줄을 지운다', async (key, count, fields) => {
  const { both, old, fresh } = await openTwin({ ...FULL, answer: () => ({ json: { success: false, message: '안 됩니다' } }) });
  expect(fresh.document.querySelectorAll(`[data-ps-edit-${key}]`)).toHaveLength(count);
  for (let index = 0; index < count; index += 1) {
    await both((side) => nth(side, `[data-ps-edit-${key}]`, index));
    for (const id of fields) {
      const value = (side: Side) => side.document.getElementById(id) as HTMLInputElement;
      expect(value(fresh).value).toBe(value(old).value);
    }
    const news = await both((side) => nth(side, `[data-ps-del-${key}]`, index));
    expect(news.some((line) => line.startsWith('확인 ')), `${index}번째 줄`).toBe(true);
  }
});

it('자료가 하나도 없는 회사', async () => {
  const { both, fresh } = await openTwin({ phone: true });
  expect(fresh.document.querySelectorAll('.wdps-empty')).toHaveLength(3);
  await both((side) => press(side, '[data-ps-tab="note"]'));
});

it('큰 화면으로 열었다가 줄이면 그때 휴대폰 모양이 되고, 다시 넓혀도 그대로다', async () => {
  const { both, fresh } = await openTwin({ ...FULL, phone: false });
  expect(fresh.document.querySelector('.wdps-shell')).toBeNull();
  for (const width of [390, 1400, 390]) {
    await both((side) => side.window.happyDOM.setViewport({ width, height: 800 }));
    expect(fresh.document.querySelectorAll('.wdps-shell')).toHaveLength(1);
  }
});
