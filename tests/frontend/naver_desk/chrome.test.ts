/** 머리줄 · 칩 줄 · 메뉴 · 맨 위로. */

import { it } from 'vitest';
import { desk } from './parts';
import { same, type Setup } from './twin';

const OUTSIDE = '<div class="layout-header"></div><nav class="layout-global-nav"><div id="navbarNav" class="show"><a href="#x">메뉴</a></div></nav><p id="out">바깥</p>';
const HTML = `<div class="wb-bar wb-bar--head"><div class="wb-tabs"></div></div><div class="wb-chips">칩</div><button id="wb-totop" hidden>맨 위로</button>
  <input id="wb-find" data-phone-placeholder="짧은 말" placeholder="긴 말">${desk('<details class="wb-mno" open>번호</details>')}`;
const RECTS: Setup['rects'] = [['.layout-global-nav', { height: 56.4 }], ['.layout-header', { height: 61.6 }], ['.wb-bar--head', { top: 60, height: 130 }], ['.wb-tabs', { top: 100 }]];

it.each([true, false])('머리줄 높이를 재어 넘긴다: 휴대폰 %s', async (isPhone) => {
  await same({ html: HTML, outside: OUTSIDE, isPhone, rects: RECTS }, async (side) => {
    await side.fire('#navbarNav', 'shown.bs.collapse');
    await side.width(!isPhone);
    await side.fireWindow('resize');
    await side.fireWindow('resize');
    await side.wait(130);
  });
  await same({ html: '<div class="wb-bar--head"></div>', isPhone }, (side) => side.fire('.wb-bar--head', 'shown.bs.collapse'));
});

it.each([true, false])('펼친 메뉴의 바깥을 누르면 접는다: 휴대폰 %s', async (isPhone) => {
  await same({ html: HTML, outside: OUTSIDE, isPhone }, async (side) => {
    await side.click('#navbarNav a');
    await side.click('#out');
    await side.click('a[data-link-id="12"]');
  });
});

it.each([true, false])('한 화면 반을 넘게 내리면 맨 위로가 보인다: 휴대폰 %s', async (isPhone) => {
  await same({ html: HTML, isPhone }, async (side) => {
    for (const y of [0, 5000, 10]) {
      Object.defineProperty(window, 'scrollY', { value: y, configurable: true });
      await side.fireWindow('scroll');
      await side.wait(20);
    }
    await side.click('#wb-totop');
  });
});

it('칩 줄은 끝까지 밀었을 때만 흐린 끝을 지운다', async () => {
  await same({ html: HTML, isPhone: true }, async (side) => {
    const chips = document.querySelector<HTMLElement>('.wb-chips') as HTMLElement;
    Object.defineProperties(chips, { clientWidth: { value: 300 }, scrollWidth: { value: 500 }, scrollLeft: { value: 0, writable: true } });
    for (const left of [0, 197, 198, 200]) {
      (chips as unknown as { scrollLeft: number }).scrollLeft = left;
      await side.fire('.wb-chips', 'scroll');
    }
    await side.fire('#wb-queue', 'scroll');
  });
});
