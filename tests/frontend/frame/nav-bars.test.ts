/** 폰 아래 탭 줄 · 태블릿 왼쪽 줄 · 확인 대기 숫자 · 탭 줄 높이. 옛 스크립트와 새 묶음을 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { nextTurn } from '../support/turn';
import { page, put, run, same, type Note, type Pair } from './head_old_and_new';
import oldBottom from '../../../static/js/foms/bottom-nav-shell.js?raw';
import oldBadge from '../../../static/js/foms/foms-nav-triage-badge.js?raw';
import oldRail from '../../../static/js/foms/tablet-rail-nav.js?raw';
import oldSticky from '../../../static/js/erp-sub-nav-sticky.js?raw';

const fire = (target: EventTarget, type: string, more: object = {}): void => {
  target.dispatchEvent(Object.assign(new Event(type, { bubbles: true }), more));
};
const find = <T extends Element = HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;
const swapped = 'foms:erp-shell-fragment-swapped';

const SHELL = '<div data-erp-mobile-shell><h1 class="erp-mobile-shell-header__title">처음</h1><nav class="erp-mobile-bottom-nav">'
  + ['dashboard', 'as', 'my_commission'].map((id) => `<a class="erp-mobile-bottom-nav__item" data-foms-nav-id="${id}"><b>${id}</b></a>`).join('')
  + '</nav></div>';

const screen = (note: Note): void => {
  note(document.body.innerHTML, document.documentElement.getAttribute('data-foms-active-nav'));
};

const bottom = (reduced = false): Pair => ({
  old: () => run(oldBottom),
  now: () => import('../../../frontend/frame/nav/bottom-nav'),
  names: ['__FOMS_BOTTOM_NAV_SHELL_BOUND', 'fomsSyncMobileBottomNav'],
  prepare: () => {
    history.replaceState(null, '', '/erp/as/list');
    document.body.innerHTML = SHELL;
    put(window, 'matchMedia', () => () => ({ matches: reduced }));
  },
});

const tap = (button = 0): void => fire(find('[data-foms-nav-id="as"] b'), 'pointerdown', { button });

describe('폰 아래 탭 줄', () => {
  it('주소에 맞는 칸을 강조하고 제목을 바꾼다', async () => {
    const log = await same(bottom(), ({ note }) => {
      fire(document, 'DOMContentLoaded');
      screen(note);
      for (const url of ['/erp/dashboard?a=1', '/erp/ashley', 'http://[깨짐', '/erp/my-commission/2']) {
        fire(document, swapped, { detail: { url } });
        screen(note);
      }
      fire(document, swapped);
      screen(note);
      history.pushState(null, '', '/erp/dashboard');
      fire(window, 'popstate');
      screen(note);
      page.fomsSyncMobileBottomNav(null);
      screen(note);
      document.querySelector('[data-erp-mobile-shell]')!.removeAttribute('data-erp-mobile-shell');
      fire(document, swapped, { detail: { url: '/erp/as' } });
      screen(note);
    });
    expect(log[0]![1]).toBe('as');
    expect(log[0]![0]).toContain('>AS</h1>');
  });

  it('누르면 잠깐 반응하고, 두 번 실려도 한 번만 건다', async () => {
    const log = await same(bottom(), async ({ note, again }) => {
      await again();
      fire(document, 'DOMContentLoaded');
      tap(2);
      screen(note);
      tap();
      screen(note);
      fire(find('[data-foms-nav-id="as"]'), 'animationend');
      screen(note);
      tap();
      vi.advanceTimersByTime(319);
      screen(note);
      vi.advanceTimersByTime(1);
      screen(note);
      fire(find('.erp-mobile-bottom-nav'), 'pointerdown', { button: 0 });
      screen(note);
    });
    expect(log[1]![0]).toContain('is-tap-ack');
    expect(log[2]![0]).not.toContain('is-tap-ack');
  });

  it('움직임을 줄인 기기에서는 반응이 없다', async () => {
    const log = await same(bottom(true), ({ note }) => {
      fire(document, 'DOMContentLoaded');
      tap();
      screen(note);
    });
    expect(log[0]![0]).not.toContain('is-tap-ack');
  });
});

/** 위 묶음은 높이 100 에 안이 300 이고, 칸은 50 씩이다. 보이는 크기는 배율 1.25 가 곱해져 있다. */
function sizeRail(menuHeight: () => number): void {
  const menu = find('.foms-tablet-rail__menu');
  put(menu, 'clientHeight', menuHeight);
  put(menu, 'offsetHeight', menuHeight);
  put(menu, 'scrollHeight', () => 300);
  put(menu, 'getBoundingClientRect', () => () => ({ top: 0, bottom: menuHeight() * 1.25, height: menuHeight() * 1.25 }));
  menu.querySelectorAll<HTMLElement>('a').forEach((item, at) => {
    put(item, 'getBoundingClientRect', () => () => {
      const top = (at * 50 - menu.scrollTop) * 1.25;
      return { top, bottom: top + 62.5 };
    });
  });
}

let height = 100;
let resized: () => void = () => {};

const rail = (shown = 100): Pair => ({
  old: () => run(oldRail),
  now: () => import('../../../frontend/frame/nav/tablet-rail'),
  names: ['__FOMS_TABLET_RAIL_NAV_BOUND'],
  prepare: (note) => {
    height = shown;
    history.replaceState(null, '', '/');
    put(window, 'ResizeObserver', () => class {
      constructor(done: () => void) { resized = done; }
      observe(target: Element): void { note('지켜봄', target.className); }
    });
    document.body.innerHTML = '<nav class="foms-tablet-rail"><div class="foms-tablet-rail__menu">'
      + ['/erp', '/erp/as', '/erp/dashboard', '/erp/history/'].map((href) => `<a class="foms-tablet-rail__item" href="${href}">x</a>`).join('')
      + '<a class="foms-tablet-rail__item is-active" href="/erp/production/first" data-foms-rail-match="/erp/production">생산</a></div></nav>';
    sizeRail(() => height);
  },
});

const look = (note: Note): void => {
  note(document.body.innerHTML, find('.foms-tablet-rail__menu').scrollTop);
};
const move = (path: string, note: Note, type = swapped): void => {
  history.pushState(null, '', path);
  fire(type === 'popstate' ? window : document, type);
  look(note);
};

describe('태블릿 왼쪽 줄', () => {
  it('가장 길게 맞는 칸을 강조하고, 안 보이는 칸까지만 굴린다', async () => {
    const log = await same(rail(), async ({ note, again }) => {
      look(note);
      for (const path of ['/erp/as/3', '/erp/ashley', '/erp/history', '/other', '/erp/production/board']) move(path, note);
      move('/erp/dashboard/', note, 'popstate');
      height = 40;
      resized();
      look(note);
      await again();
      move('/erp', note);
    });
    expect(log.map((line) => line[1])).toContain(150);
  });

  it('줄이 안 보이면 화면이 바뀌어도 굴리지 않는다', async () => {
    const log = await same(rail(0), ({ note }) => {
      move('/erp/production', note);
      height = 100;
      move('/erp/production/2', note);
      resized();
      look(note);
    });
    expect(log.map((line) => line[1])).toEqual(expect.arrayContaining([0, 150]));
  });

  it('줄이 없는 화면에서는 아무것도 하지 않는다', async () => {
    const log = await same(rail(), () => { fire(window, 'popstate'); }, () => { document.body.innerHTML = ''; });
    expect(log).toEqual([]);
    expect(page.__FOMS_TABLET_RAIL_NAV_BOUND).toBeUndefined();
  });
});

const BADGES = '<b data-foms-nav-triage-badge hidden></b><b data-foms-nav-triage-badge hidden></b>';
let answer: { ok: boolean; status?: number; body?: unknown } | null = null;

const badge = (state = 'complete'): Pair => ({
  old: () => run(oldBadge),
  now: () => import('../../../frontend/frame/nav/triage-badge'),
  names: ['__FOMS_NAV_TRIAGE_BADGE_BOUND'],
  prepare: (note) => {
    put(document, 'readyState', () => state);
    document.body.innerHTML = BADGES;
    put(globalThis, 'fetch', () => (url: string, options: unknown) => {
      note('fetch', url, options);
      return answer
        ? Promise.resolve({ ok: answer.ok, status: answer.status, json: () => Promise.resolve(answer!.body) })
        : Promise.reject(new Error('끊김'));
    });
  },
});

const settle = async (note: Note): Promise<void> => {
  await nextTurn();
  note(document.body.innerHTML);
};
const count = (value: unknown) => ({ ok: true, body: { success: true, data: { count: value } } });

describe('확인 대기 숫자', () => {
  it('받은 숫자를 칠하고, 화면이 바뀌면 다시 묻지 않고 칠한다', async () => {
    answer = count('7');
    const log = await same(badge(), async ({ note, again }) => {
      await settle(note);
      document.body.innerHTML = BADGES;
      await again();
      fire(document, swapped);
      await settle(note);
    });
    expect(log.filter((line) => line[0] === 'fetch')).toHaveLength(1);
    expect(log[log.length - 1]![0]).toContain('>7</b>');
  });

  it.each([
    ['0 개', count(0)],
    ['숫자가 아님', count('많음')],
    ['실패라는 답', { ok: true, body: { success: false, data: { count: 3 } } }],
    ['서버 오류', { ok: false, status: 500 }],
    ['끊김', null],
  ])('%s 이면 숨긴 채 둔다', async (_name, given) => {
    answer = given;
    const log = await same(badge('loading'), async ({ note }) => {
      fire(document, 'DOMContentLoaded');
      await settle(note);
      fire(document, swapped);
      await settle(note);
    });
    expect(log[log.length - 1]![0]).toBe(BADGES.split('badge hidden').join('badge="" hidden=""'));
  });

  it('숫자 자리가 없으면 묻지 않는다', async () => {
    const log = await same(badge(), () => { fire(document, swapped); }, () => { document.body.innerHTML = ''; });
    expect(log).toEqual([]);
  });
});

let navHeight = 60;

const sticky = (style: string, state = 'complete', zoom = '1.25'): Pair => ({
  old: () => run(oldSticky),
  now: () => import('../../../frontend/frame/nav/sub-nav-sticky'),
  names: ['fomsUiZoom'],
  prepare: (note) => {
    navHeight = 60;
    put(document, 'readyState', () => state);
    document.documentElement.setAttribute('data-foms-ui-zoom', zoom);
    page.fomsUiZoom = () => Number(document.documentElement.getAttribute('data-foms-ui-zoom')) || 1;
    put(window, 'ResizeObserver', () => class {
      constructor(private readonly done: () => void) { page.resized = this.done; }
      observe(target: Element): void { note('지켜봄', target.tagName); }
    });
    document.body.innerHTML = `<nav class="layout-global-nav" style="${style}"></nav>`;
    put(find('nav'), 'getBoundingClientRect', () => () => ({ height: navHeight }));
  },
});

const gap = (note: Note): void => note(document.documentElement.style.getPropertyValue('--foms-global-nav-sticky-h'));

describe('탭 줄 높이', () => {
  it('붙어 있는 메뉴의 높이를 배율로 나눠 넣고, 크기가 바뀌면 다시 넣는다', async () => {
    const log = await same(sticky('position: sticky', 'loading'), ({ note }) => {
      gap(note);
      fire(document, 'DOMContentLoaded');
      gap(note);
      navHeight = 100;
      fire(window, 'resize');
      gap(note);
      navHeight = 0;
      page.resized();
      gap(note);
    });
    expect(log.filter((line) => line[0] !== '지켜봄')).toEqual([[''], ['48px'], ['80px'], ['0px']]);
  });

  it.each(['position: static', 'position: sticky; display: none'])('%s 이면 0px', async (style) => {
    const log = await same(sticky(style, 'complete', ''), ({ note }) => { gap(note); });
    expect(log[log.length - 1]).toEqual(['0px']);
  });
});
