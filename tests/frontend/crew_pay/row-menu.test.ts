/** 내역 표의 [⋯] 가 줄의 단추를 모으고 여닫는 것이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { need, press, settled } from '../support/screen';
import { DIALOG, PANEL, expectSame, openPerson, pressText, replies } from './detail-support';
import type { Same } from './detail-support';
import { fixToday } from './support';
import type { Opened } from './support';

fixToday();

const run = (act: (opened: Opened) => Promise<unknown>, month: object = {}): Promise<Same> => (
  expectSame(() => ({ isAdmin: true, replies: replies(month) }), async (opened) => {
    await openPerson(opened);
    return act(opened);
  }));
const menus = ({ root }: Opened): HTMLElement[] => [...root.querySelectorAll<HTMLElement>(`${PANEL} .s-ipp-menu`)];
/** 열린 메뉴마다 단추 글. */
const openOnes = (opened: Opened): string[][] => menus(opened)
  .filter((menu) => menu.classList.contains('is-open') && !need(menu, '.s-ipp-menulist').hidden && need(menu, '.s-ipp-more').getAttribute('aria-expanded') === 'true')
  .map((menu) => Array.from(menu.querySelectorAll('.s-ipp-menuitem'), ({ textContent }) => textContent));
async function pressMore(opened: Opened, at: number): Promise<void> {
  need(menus(opened)[at] as HTMLElement, '.s-ipp-more').click();
  await settled();
}
async function pressEscape(): Promise<void> {
  document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  await settled();
}

describe('줄의 단추', () => {
  it('제품 칸 [⋯] 하나에 모이고, 줄에는 늘어서지 않는다', async () => {
    const { seen } = await run(async (opened) => {
      const loose = [...opened.root.querySelectorAll(`${PANEL} tr:not(.s-ipp-cleared) .s-ipp-undo, ${PANEL} .s-ipm-btns button`)].length;
      return [loose, menus(opened).map((menu) => Array.from(menu.querySelectorAll('.s-ipp-menuitem'), ({ textContent }) => textContent))];
    });
    const [loose, items] = seen as [number, string[][]];
    expect(loose).toBe(0);
    expect(items[0]).toEqual(expect.arrayContaining(['시공자 바꾸기', '이 품목 빼기']));
    expect(items.flat()).toEqual(expect.arrayContaining(['정한 시공자 되돌리기', '이 줄 시공비 자동으로 되돌리기', '고치기', '지우기']));
  });
  it('추가 금액 빼기는 [⋯] 에 넣지 않고 금액 옆에 둔다', async () => {
    const { seen } = await run(async (opened) => {
      const buttons = [...opened.root.querySelectorAll<HTMLButtonElement>(`${PANEL} .s-ipp-xline .s-ipp-xdel`)];
      const names = buttons.map((button) => [button.textContent, button.getAttribute('aria-label')]);
      buttons[0]?.click();
      await settled();
      return [names, need(opened.root, DIALOG).textContent.includes('추가 금액 빼기')];
    });
    expect(seen).toEqual([[['빼기', '사다리차 30,000원 빼기'], ['빼기', '철거 15,000원 빼기']], true]);
  });
  it('마감한 달에는 [⋯] 가 없다', async () => {
    const { seen } = await run((opened) => Promise.resolve(menus(opened).length), { closed: true });
    expect(seen).toBe(0);
  });
});

describe('여닫기', () => {
  it('하나를 열면 다른 것은 닫히고, 다시 누르거나 바깥을 누르면 닫힌다', async () => {
    const { seen } = await run(async (opened) => {
      const counts: number[] = [];
      const count = (): void => { counts.push(openOnes(opened).length); };
      await pressMore(opened, 0); count();
      await pressMore(opened, 1); count();
      await pressMore(opened, 1); count();
      await pressMore(opened, 0); count();
      await press(opened.root, `${PANEL} .s-ipp-ph`); count();
      return counts;
    });
    expect(seen).toEqual([1, 1, 0, 1, 0]);
  });
  it('Esc 는 메뉴만 닫고, 한 번 더 누르면 내역 창을 닫는다', async () => {
    const { seen } = await run(async (opened) => {
      const isOn = (): boolean => need(opened.root, PANEL).classList.contains('is-on');
      await pressMore(opened, 0);
      await pressEscape();
      const first = [openOnes(opened).length, isOn()];
      await pressEscape();
      return [first, isOn()];
    });
    expect(seen).toEqual([[0, true], false]);
  });
  it('고르면 메뉴가 닫히고 창이 뜬다', async () => {
    const { seen } = await run(async (opened) => {
      await pressMore(opened, 0);
      await pressText(need(opened.root, PANEL), '이 품목 빼기');
      return [openOnes(opened).length, need(opened.root, DIALOG).hidden];
    });
    expect(seen).toEqual([0, false]);
  });
});
