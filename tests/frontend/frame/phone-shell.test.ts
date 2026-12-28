/** 아래 탭 높이 · 메뉴 서랍 · 뒤로 단추가 옛 휴대폰 셸과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import oldText from '../../../static/js/runtime/erp-mobile-shell.js?raw';
import { page, put, run, same, type Note, type Pair } from './head_old_and_new';

const WIDE = '(min-width: 992px)';
const COARSE = '(pointer: coarse)';
const media = new Set<string>();
const NAV = '<nav class="erp-mobile-bottom-nav"></nav>';
const DRAWER = '<div id="erp-mobile-menu-drawer"><a href="#one">하나</a><a id="plain">둘</a></div>';

/** 크기를 지켜보는 도구. 시험이 알릴 때를 정한다. */
let tell: (entries: object[]) => void = () => {};

const pair: Pair = {
  old: () => run(oldText),
  now: () => import('../../../frontend/frame/shell/phone-shell'),
  names: ['__ERP_MOBILE_SHELL_BOUND', '__FOMS_EARLY_TAP_BOUND', 'bootstrap', 'ResizeObserver', 'matchMedia'],
  prepare: (note) => {
    media.clear();
    page.matchMedia = (query: string) => ({ get matches() { return media.has(query); } });
    page.ResizeObserver = class {
      constructor(listener: (entries: object[]) => void) { tell = listener; }
      observe(target: Element): void { note('지켜봄', target.id); }
      unobserve(target: Element): void { note('그만 봄', target.id); }
    };
    watchHeight(note);
    watchLeaving(note);
  },
};

function watchHeight(note: Note): void {
  const { style } = document.documentElement;
  const write = style.setProperty.bind(style);
  put(style, 'setProperty', () => (name: string, value: string) => { note('높이', name, value); write(name, value); });
}

function watchLeaving(note: Note): void {
  const real = window.location;
  put(window, 'location', () => new Proxy(real, {
    get: (_, name) => Reflect.get(real, name),
    set: (_, name, value) => { note('문서 열기', name, value); return true; },
  }));
  vi.spyOn(window.history, 'back').mockImplementation(() => note('뒤로'));
}

const ready = (): void => { document.dispatchEvent(new Event('DOMContentLoaded')); };
const swapped = (): void => { document.dispatchEvent(new Event('foms:main-content-swapped')); };
const nav = (): HTMLElement => document.querySelector<HTMLElement>('.erp-mobile-bottom-nav')!;
const only = (log: unknown[][], what: string): unknown[] => log.filter(([name]) => name === what).map((line) => line[line.length - 1]);

test('아래 탭 높이를 바뀔 때만 적는다', async () => {
  const log = await same(pair, () => {
    ready();
    const size = (blockSize: number): void => tell([{ target: null }, { target: nav(), borderBoxSize: [{ blockSize }] }]);
    [60.4, 60.2, 0, 72.5].forEach(size);
    tell([{ target: nav() }]);
    put(nav(), 'offsetHeight', () => 55);
    tell([{ target: nav(), borderBoxSize: [] }]);
    tell([]);
    tell([{ target: document.body, borderBoxSize: [{ blockSize: 9 }] }]);
  }, () => { document.body.innerHTML = NAV; });
  expect(only(log, '높이')).toEqual(['60px', '0px', '73px', '0px', '55px']);
});

test.each([[[WIDE], '0px'], [[WIDE, COARSE], '60px'], [[COARSE], '60px'], [[], '60px']])('%j 이면 %s', async (on, height) => {
  const log = await same(pair, () => {
    on.forEach((query) => media.add(query));
    ready();
    tell([{ target: nav(), borderBoxSize: [{ blockSize: 60 }] }]);
  }, () => { document.body.innerHTML = NAV; });
  expect(only(log, '높이')).toEqual([height]);
});

test('화면을 갈아 끼우면 새 아래 탭을 지켜본다', async () => {
  const log = await same(pair, () => {
    ready();
    for (const id of ['a', 'a', 'b', '', 'c']) {
      if (nav()?.id !== id) document.body.innerHTML = id ? NAV.replace('<nav', `<nav id="${id}"`) : '';
      swapped();
    }
  });
  expect(log).toEqual([['지켜봄', 'a'], ['그만 봄', 'a'], ['지켜봄', 'b'], ['그만 봄', 'b'], ['지켜봄', 'c']]);
});

test('서랍의 링크를 누르면 서랍을 한 번 닫는다', async () => {
  const log = await same(pair, ({ note }) => {
    ready();
    expect(document.getElementById('erp-mobile-menu-drawer')!.dataset.fomsDrawerLinksBound).toBeUndefined();
    page.bootstrap = { Offcanvas: { getOrCreateInstance: (drawer: Element) => ({ hide: () => note('닫음', drawer.id) }) } };
    swapped();
    swapped();
    document.querySelectorAll('a').forEach((link) => link.click());
  }, () => { document.body.innerHTML = DRAWER; });
  expect(only(log, '닫음')).toEqual(['erp-mobile-menu-drawer']);
});

test.each([
  [2, ' /erp/as ', '', undefined],
  [1, ' /erp/as ', 'https://x.test/a', '/erp/as'],
  [1, ' ', 'https://x.test/a', 'https://x.test/a'],
  [1, null, '', '/erp/dashboard'],
])('뒤로: 기록 %i · 적힌 주소 %j · 온 곳 %j', async (length, href, referrer, opened) => {
  const log = await same(pair, () => {
    put(window.history, 'length', () => length);
    put(document, 'referrer', () => referrer);
    ready();
    swapped();
    document.querySelector('button')!.click();
  }, () => {
    document.body.innerHTML = '<button data-foms-shell-back></button>';
    if (href !== null) document.querySelector('button')!.setAttribute('data-foms-shell-back-href', href);
  });
  expect(log).toEqual([opened ? ['문서 열기', 'href', opened] : ['뒤로']]);
});

test('첫 누름 스크립트가 있으면 뒤로 단추를 묶지 않는다', async () => {
  const log = await same(pair, () => {
    ready();
    document.querySelector('button')!.click();
  }, () => {
    page.__FOMS_EARLY_TAP_BOUND = true;
    document.body.innerHTML = '<button data-foms-shell-back></button>';
  });
  expect(log).toEqual([]);
});

test('두 번 실어도 한 번만 묶는다', async () => {
  const log = await same(pair, async ({ note, again }) => {
    note('표시', page.__ERP_MOBILE_SHELL_BOUND);
    await again();
    ready();
  }, () => { document.body.innerHTML = NAV; });
  expect(log).toEqual([['표시', true], ['지켜봄', '']]);
});
