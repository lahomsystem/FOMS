/** 내역 창의 자리 맞추기, 재시공 줄로 내려가기, 확인 필요로 넘어가기를 옛것과 견준다. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import { detailPart } from '../../../frontend/crew_pay/tab/panel/part';
import { createTab } from '../../../frontend/crew_pay/tab/state';
import { need, settled } from '../support/screen';
import { PANEL, busy, expectSame, giveRows, openPerson, pressText, replies } from './detail-support';
import { fixToday, monthData, oldNames, openNew, openOld } from './support';
import type { OldTab, Opened } from './support';

fixToday();
afterEach(() => { vi.restoreAllMocks(); });

const frame = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 40); });
const placeOf = ({ root }: Opened): string => ['--s-ip-top', '--s-ip-stick'].map((name) => root.style.getPropertyValue(name)).join();

/** 화면 위에 줄 하나를 놓는다. 자리는 나중에 바꿀 수 있다. */
function putBar(tag: string, className: string, position: string, box: { top: number; height: number }): HTMLElement {
  const bar = document.createElement(tag);
  bar.className = className;
  bar.setAttribute('data-test-bar', '1');
  bar.style.position = position;
  bar.getBoundingClientRect = () => ({ top: box.top, height: box.height, bottom: box.top + box.height }) as DOMRect;
  document.body.append(bar);
  return bar;
}
const clearBars = (): void => { for (const bar of document.querySelectorAll('[data-test-bar]')) bar.remove(); };
afterEach(() => {
  clearBars();
  for (const node of [document.documentElement, document.body]) node.style.removeProperty('zoom');
});

type Bar = Parameters<typeof putBar>;
const HEADER: Bar = ['header', '', 'sticky', { top: 0, height: 57 }];

describe('자리 맞추기', () => {
  it.each<[string, Bar[], string, string, string]>([
    ['줄이 없음', [], '', '', '0px,0px'],
    ['머리줄 하나', [HEADER], '', '', '57px,57px'],
    ['머리줄과 그 밑의 메뉴 줄', [HEADER, ['nav', '', 'sticky', { top: 57, height: 40 }]], '', '', '57px,97px'],
    ['가장 낮은 자리에 걸친 줄', [HEADER, ['nav', '', 'fixed', { top: 240, height: 20 }], ['nav', '', 'fixed', { top: 241, height: 90 }]], '', '', '57px,260px'],
    ['붙지 않는 줄은 세지 않음', [HEADER, ['div', 'navbar', 'static', { top: 0, height: 200 }], ['div', 'navbar', 'fixed', { top: 1, height: 70 }]], '', '', '71px,71px'],
    ['높이가 없거나 위로 지나간 줄', [['header', '', 'fixed', { top: 0, height: 0 }], ['nav', '', 'fixed', { top: -80, height: 60 }]], '', '', '0px,0px'],
    ['화면을 줄여 보는 중', [HEADER], '0.8', '', '71px,71px'],
    ['두 곳의 배율을 곱함', [HEADER], '0.8', '1.5', '47px,47px'],
  ])('%s', async (_name, bars, rootZoom, bodyZoom, expected) => {
    const real = window.getComputedStyle.bind(window);
    vi.spyOn(window, 'getComputedStyle').mockImplementation((node) => {
      const style = real(node);
      const zoom = node === document.documentElement ? rootZoom : bodyZoom;
      if (node !== document.documentElement && node !== document.body) return style;
      return { zoom, position: 'static', getPropertyValue: (name: string) => (name === 'zoom' ? zoom : style.getPropertyValue(name)) } as CSSStyleDeclaration;
    });
    const { seen } = await expectSame(() => ({ replies: replies() }), async (opened) => {
      clearBars();
      for (const bar of bars) putBar(...bar);
      await openPerson(opened);
      return placeOf(opened);
    });
    expect(seen).toBe(expected);
  });
  it('스크롤하거나 창 크기를 바꾸면 한 프레임에 한 번만 다시 맞춘다', async () => {
    const { seen } = await expectSame(() => ({ replies: replies() }), async (opened) => {
      clearBars();
      const box = { top: 0, height: 50 };
      putBar('header', '', 'sticky', box);
      await openPerson(opened);
      const looks = [placeOf(opened)];
      const asked = vi.spyOn(window, 'requestAnimationFrame');
      for (const [name, height] of [['scroll', 60], ['resize', 70]] as const) {
        box.height = height;
        asked.mockClear();
        for (let turn = 0; turn < 3; turn += 1) window.dispatchEvent(new Event(name));
        looks.push(`${placeOf(opened)} ${asked.mock.calls.length}`);
        await frame();
        looks.push(placeOf(opened));
      }
      asked.mockRestore();
      return looks;
    });
    expect(seen).toEqual(['50px,50px', '50px,50px 1', '60px,60px', '60px,60px 1', '70px,70px']);
  });
  it('떠난 화면은 다시 맞추지 않는다', async () => {
    giveRows();
    const opened = await openNew({ replies: replies() });
    opened.shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    const asked = vi.spyOn(window, 'requestAnimationFrame');
    window.dispatchEvent(new Event('scroll'));
    window.dispatchEvent(new Event('resize'));
    expect(asked).not.toHaveBeenCalled();
  });
});

it('재시공 금액 정하기를 누르면 금액을 정할 첫 줄로 내려간다', async () => {
  const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies() }), async (opened) => {
    const moved: unknown[] = [];
    vi.spyOn(HTMLElement.prototype, 'scrollIntoView').mockImplementation(function scroll(this: HTMLElement, how) { moved.push([this.textContent, how]); });
    await openPerson(opened);
    const chip = Array.from(need(opened.root, PANEL).querySelectorAll<HTMLElement>('[role="button"]')).find(({ textContent }) => textContent.includes('재시공 금액 정하기'));
    chip?.click();
    await settled();
    return moved;
  });
  expect(seen).toHaveLength(1);
});

it('자수 넣기는 창을 닫고 그 품목의 확인 필요를 연다', async () => {
  giveRows();
  const oldOpened = await openOld();
  const oldFunctions = (window as unknown as { FomsSettleInstallerPay: Record<string, (...values: unknown[]) => void> }).FomsSettleInstallerPay;
  const names = oldNames();
  const old = { names, tab: names.mounts[0] as OldTab };
  const nowOpened = await openNew({ tab: 'other' });
  const now = { tab: createTab(nowOpened.root) };
  expect(oldOpened.root).toBe(old.tab.root);
  const data = monthData({ people: [busy()] });
  const calls: { old: unknown[]; now: unknown[] } = { old: [], now: [] };
  const isOpen = (root: HTMLElement): boolean => need(root, PANEL).classList.contains('is-on');
  oldFunctions.showIssues = (_tab, target) => { calls.old.push([target, isOpen(old.tab.root)]); };
  now.tab.parts.issues = { ...now.tab.parts.issues, show: (target) => { calls.now.push([{ order_id: target?.orderId, item_ref: target?.itemRef }, isOpen(now.tab.root)]); } };
  now.tab.parts.detail = detailPart(now.tab);
  for (const { state } of [old.tab, now.tab]) Object.assign(state, { data: structuredClone(data) });
  old.names.run('openPanel', old.tab, 'key-홍길동');
  now.tab.parts.detail.open('key-홍길동');
  for (const { root } of [old.tab, now.tab]) await pressText(need(root, PANEL), '자수 넣기');
  expect(calls.old).toEqual([[{ order_id: 33, item_ref: 'd' }, false]]);
  expect(calls.now).toEqual(calls.old);
});
