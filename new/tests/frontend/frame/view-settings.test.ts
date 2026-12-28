/** 옛 보기 설정 스크립트 다섯과 새 묶음 하나가 같은 화면을 만들고 같은 값을 저장하는지 본다. */
import { expect, test, vi } from 'vitest';
import fontText from '../../../static/js/foms/font-scale.js?raw';
import densityText from '../../../static/js/foms/tablet-density-toggle.js?raw';
import themeText from '../../../static/js/foms/theme.js?raw';
import zoomText from '../../../static/js/foms/ui-zoom.js?raw';
import keyboardText from '../../../static/js/foms/visual-viewport.js?raw';
import densityHtml from '../../../templates/frame/head/density.html?raw';
import fontHtml from '../../../templates/frame/head/font_scale.html?raw';
import themeHtml from '../../../templates/frame/head/theme_toggle.html?raw';
import zoomHtml from '../../../templates/frame/head/ui_zoom.html?raw';
import { plainHtml } from '../support/screen';
import { page, put, run, same, type Pair, type Stage } from './head_old_and_new';

const PHONE = '(max-width: 991.98px)';
const DARK = '(prefers-color-scheme: dark)';
const root = document.documentElement;
let media: Record<string, { matches: boolean; target: EventTarget }>;
let keyboard: EventTarget & { height: number; offsetTop: number };

const controls = (): string => plainHtml(themeHtml + zoomHtml + zoomHtml + fontHtml + fontHtml)
  + plainHtml(densityHtml).replace('data-density-target=""', 'data-density-target=".grid"');

const pair: Pair = {
  old: () => [keyboardText, themeText, zoomText, fontText, densityText].forEach(run),
  now: () => import('../../../frontend/frame/head/view-settings'),
  names: ['FomsTheme', 'fomsUiZoom', 'fomsApplyFs', '__FOMS_THEME_CLICK_BOUND', '__FOMS_THEME_OFFCANVAS_BOUND', '__FOMS_THEME_SWAP_BOUND',
    '__FOMS_THEME_VIEWPORT_BOUND', '__FOMS_DENSITY_TOGGLE_BOUND'],
  prepare(note) {
    document.head.innerHTML = '<meta name="color-scheme" content=""><meta name="theme-color" content="">';
    document.body.innerHTML = `${controls()}<div class="grid"></div><div class="grid"></div><p id="elsewhere">다른 곳</p><div id="erp-mobile-menu-drawer"></div>`;
    root.setAttribute('data-foms-fs-key', 'fs-key');
    root.setAttribute('data-foms-ui-zoom-key', 'zoom-key');
    media = { [PHONE]: { matches: true, target: new EventTarget() }, [DARK]: { matches: false, target: new EventTarget() } };
    vi.spyOn(window, 'matchMedia').mockImplementation((query) => {
      const { target } = media[query]!;
      return { get matches() { return media[query]!.matches; }, addEventListener: target.addEventListener.bind(target) } as unknown as MediaQueryList;
    });
    keyboard = Object.assign(new EventTarget(), { height: 700, offsetTop: 0 });
    put(window, 'visualViewport', () => keyboard);
    put(window, 'innerHeight', () => 1000);
    put(document, 'readyState', () => 'complete');
    window.addEventListener('resize', () => note('크기 다시 잼'));
    page.fomsApplyFs = (href?: string) => {
      note('글자 크기 붙임', href, localStorage.getItem('fs-key'));
      root.setAttribute('data-foms-fs', localStorage.getItem('fs-key') ?? '1');
    };
  },
};

function look({ note }: Stage, word: string): void {
  note(word, root.getAttributeNames().sort().map((name) => [name, root.getAttribute(name)]), document.head.innerHTML, document.body.innerHTML,
    Array.from(document.querySelectorAll<HTMLButtonElement>('button'), (button) => button.disabled), { ...localStorage });
}

function press(stage: Stage, selector: string): void {
  const button = document.querySelector(selector)!;
  Reflect.set(button, 'disabled', false);
  const event = new MouseEvent('click', { bubbles: true, cancelable: true });
  button.dispatchEvent(event);
  look(stage, `${selector} 누름 · 막음 ${event.defaultPrevented}`);
}

const say = (name: string, detail?: unknown): void => { document.dispatchEvent(new CustomEvent(name, { detail })); };
const stored = (key: string, value: string) => (): void => localStorage.setItem(key, value);
const refuseStorage = (method: 'getItem' | 'setItem' | 'removeItem') => (): void => {
  put(window, 'localStorage', () => new Proxy({}, { get: (_target, name) => (name === method ? () => { throw new Error('막힘'); } : () => null) }));
};
const flip = (query: string, matches: boolean): void => { media[query]!.matches = matches; media[query]!.target.dispatchEvent(new Event('change')); };

test('처음 실으면 화면을 저장한 값에 맞춘다', async () => {
  await same(pair, (stage) => look(stage, '처음'));
  expect(root.getAttribute('data-theme')).toBe('light');
  expect(root.style.getPropertyValue('--foms-keyboard-h')).toBe('300px');
  expect(document.querySelector('.grid')!.getAttribute('data-foms-density')).toBe('48');
});

test('문서를 다 읽기 전이면 다 읽은 뒤에 맞춘다', async () => {
  await same(pair, (stage) => {
    look(stage, '읽는 중');
    say('DOMContentLoaded');
    look(stage, '다 읽음');
  }, () => { put(document, 'readyState', () => 'loading'); stored('foms-theme', 'dark')(); stored('foms_tablet_density', '56')(); });
  expect(root.getAttribute('data-theme')).toBe('dark');
});

test.each(['light', 'dark', 'system'])('테마를 고르면 저장하고 바로 바꾼다: %s', async (option) => {
  for (const dark of [false, true]) {
    for (const phone of [false, true]) {
      await same(pair, (stage) => press(stage, `[data-foms-theme-option="${option}"]`), () => { media[DARK]!.matches = dark; media[PHONE]!.matches = phone; });
      expect(localStorage.getItem('foms-theme')).toBe(option);
      expect(root.getAttribute('data-theme')).toBe(phone && (option === 'dark' || (option === 'system' && dark)) ? 'dark' : 'light');
    }
  }
});

test.each(['dark', 'system', '없는 값', ''])('저장한 테마가 %s 일 때 기기 색 · 화면 폭 · 화면 바뀜을 따라간다', async (value) => {
  await same(pair, (stage) => {
    look(stage, '처음');
    flip(DARK, true); look(stage, '기기가 어두워짐');
    flip(PHONE, false); look(stage, '넓어짐');
    flip(PHONE, true); look(stage, '좁아짐');
    localStorage.setItem('foms-theme', 'light');
    flip(DARK, false); look(stage, '기기가 밝아짐');
    say('shown.bs.offcanvas'); look(stage, '다른 서랍 열림');
    document.getElementById('erp-mobile-menu-drawer')!.dispatchEvent(new Event('shown.bs.offcanvas', { bubbles: true })); look(stage, '메뉴 서랍 열림');
    localStorage.setItem('foms-theme', 'dark');
    say('foms:main-content-swapped'); look(stage, '본문 바뀜');
  }, stored('foms-theme', value));
});

test('밖에서 부르는 테마 함수가 같다', async () => {
  await same(pair, (stage) => {
    const theme = page.FomsTheme;
    stage.note('이름', Object.keys(theme).sort(), theme.isMobileThemeViewport(), theme.readStoredPreference(), theme.resolveAppliedTheme('system'), theme.resolveAppliedTheme('dark'));
    for (const act of [() => theme.set('dark'), () => theme.set('엉뚱'), () => theme.apply('light'), () => theme.apply(), () => theme.init()]) { act(); look(stage, '부름'); }
  });
});

test('색을 알리는 meta 가 없어도 테마를 바꾼다', async () => {
  await same(pair, (stage) => press(stage, '[data-foms-theme-option="dark"]'), () => { document.head.innerHTML = ''; });
});

test('화면 크기는 70~130% 안에서 10% 씩 바뀌고 100% 면 저장을 지운다', async () => {
  const log = await same(pair, (stage) => {
    for (let i = 0; i < 4; i += 1) press(stage, '[data-foms-ui-zoom-step="1"]');
    expect(localStorage.getItem('zoom-key')).toBe('130');
    press(stage, '[data-foms-ui-zoom-reset]');
    expect(localStorage.getItem('zoom-key')).toBeNull();
    for (let i = 0; i < 4; i += 1) press(stage, '[data-foms-ui-zoom-step="-1"]');
  });
  expect(localStorage.getItem('zoom-key')).toBe('70');
  expect(log.filter(([word]) => word === '크기 다시 잼')).toHaveLength(9);
});

test.each(['1.25', '0', '글', '0.7', '1.3'])('머리가 붙여 둔 화면 크기에서 이어 간다: %s', async (value) => {
  await same(pair, (stage) => { look(stage, '처음'); press(stage, '[data-foms-ui-zoom-step="1"]'); }, () => root.setAttribute('data-foms-ui-zoom', value));
});

test('글자 크기는 70~150% 안에서 바뀌고 100% 면 저장을 지운다', async () => {
  await same(pair, (stage) => {
    for (let i = 0; i < 6; i += 1) press(stage, '[data-foms-fs-step="1"]');
    expect(localStorage.getItem('fs-key')).toBe('1.5');
    press(stage, '[data-foms-fs-reset]');
    expect(localStorage.getItem('fs-key')).toBeNull();
    for (let i = 0; i < 4; i += 1) press(stage, '[data-foms-fs-step="-1"]');
  });
  expect(localStorage.getItem('fs-key')).toBe('0.7');
  expect(document.querySelector('[data-foms-fs-reset]')!.textContent).toBe('70%');
});

test('탭을 옮기거나 뒤로 가면 그 탭의 글자 크기를 다시 붙인다', async () => {
  const log = await same(pair, (stage) => {
    for (const detail of [{ url: '/orders?tab=1' }, { url: '' }, {}, undefined]) { say('foms:main-content-swapped', detail); look(stage, '옮김'); }
    localStorage.setItem('fs-key', '1.2');
    window.dispatchEvent(new Event('popstate')); look(stage, '뒤로');
  });
  expect(log.filter(([word]) => word === '글자 크기 붙임').map(([, href]) => href)).toEqual(['/orders?tab=1', undefined, undefined, undefined, undefined]);
});

test.each(['1.25', '글', '0.7', '1.5'])('머리가 붙여 둔 글자 크기를 보여 준다: %s', async (value) => {
  await same(pair, (stage) => { look(stage, '처음'); press(stage, '[data-foms-fs-step="-1"]'); }, () => root.setAttribute('data-foms-fs', value));
});

test('저장 열쇠나 머리의 함수가 없으면 저장하지 않는다', async () => {
  await same(pair, (stage) => { press(stage, '[data-foms-fs-step="1"]'); press(stage, '[data-foms-ui-zoom-step="1"]'); }, () => {
    root.removeAttribute('data-foms-fs-key');
    root.removeAttribute('data-foms-ui-zoom-key');
    delete page.fomsApplyFs;
  });
});

test.each(['40', '48', '56'])('행 높이를 고르면 표에 적고 저장한다: %s', async (value) => {
  await same(pair, (stage) => press(stage, `[data-density="${value}"]`));
  expect(localStorage.getItem('foms_tablet_density')).toBe(value);
  expect(document.querySelectorAll(`.grid[data-foms-density="${value}"]`)).toHaveLength(2);
});

test.each(['56', '99', ''])('화면이 바뀌면 저장한 행 높이를 새 표에 적는다: %s', async (value) => {
  await same(pair, (stage) => {
    for (const name of ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped']) {
      document.querySelector('.grid')!.outerHTML = '<div class="grid"></div>';
      say(name);
      look(stage, name);
    }
  }, stored('foms_tablet_density', value));
});

test.each([
  ['표를 안 적음', (toggle: Element) => toggle.removeAttribute('data-density-target')],
  ['틀린 선택자', (toggle: Element) => toggle.setAttribute('data-density-target', '[[')],
  ['없는 높이', (toggle: Element) => toggle.querySelector('button')!.setAttribute('data-density', '99')],
  ['높이를 안 적음', (toggle: Element) => toggle.querySelector('button')!.removeAttribute('data-density')],
  ['묶음 밖의 단추', (toggle: Element) => { toggle.className = ''; }],
])('행 높이 단추가 잘못 적혀 있어도 멈추지 않는다: %s', async (_name, change) => {
  await same(pair, (stage) => { look(stage, '처음'); press(stage, '.foms-density-toggle__btn'); }, () => change(document.querySelector('.foms-density-toggle')!));
});

test('두 번 실어도 행 높이와 테마는 한 번만 듣는다', async () => {
  await same(pair, async (stage) => {
    stage.note('표시', pair.names.filter((name) => name.endsWith('_BOUND')).map((name) => page[name]));
    await stage.again();
    press(stage, '[data-foms-theme-option="dark"]');
    press(stage, '[data-density="56"]');
  });
  expect(page.__FOMS_DENSITY_TOGGLE_BOUND).toBe(true);
});

test('옛 스크립트가 이미 듣고 있으면 다시 걸지 않는다', async () => {
  await same(pair, (stage) => {
    press(stage, '[data-foms-theme-option="dark"]');
    press(stage, '[data-density="56"]');
    flip(PHONE, false); look(stage, '넓어짐');
    say('foms:main-content-swapped'); look(stage, '본문 바뀜');
    document.getElementById('erp-mobile-menu-drawer')!.dispatchEvent(new Event('shown.bs.offcanvas', { bubbles: true })); look(stage, '메뉴 서랍 열림');
  }, () => pair.names.filter((name) => name.endsWith('_BOUND')).forEach((name) => { page[name] = true; }));
  expect(localStorage.getItem('foms_tablet_density')).toBeNull();
});

test('다른 곳을 누르면 아무 일도 하지 않는다', async () => {
  await same(pair, (stage) => press(stage, '#elsewhere'));
});

test.each(['getItem', 'setItem', 'removeItem'] as const)('저장소가 막혀도 화면은 바꾼다: %s', async (method) => {
  await same(pair, (stage) => {
    for (const selector of ['[data-foms-theme-option="dark"]', '[data-foms-ui-zoom-step="1"]', '[data-foms-ui-zoom-reset]', '[data-foms-fs-reset]', '[data-density="56"]']) {
      press(stage, selector);
    }
  }, () => {
    page.fomsApplyFs = undefined;
    refuseStorage(method)();
  });
  expect(root.getAttribute('data-theme')).toBe('dark');
});

test('자판이 가린 높이를 화면 크기 배율로 나눠 적는다', async () => {
  const heights: string[] = [];
  await same(pair, (stage) => {
    const measure = (word: string): void => { heights.push(root.style.getPropertyValue('--foms-keyboard-h')); look(stage, word); };
    keyboard.height = 500.4; keyboard.dispatchEvent(new Event('resize')); measure('자판 올라옴');
    keyboard.offsetTop = 100; keyboard.dispatchEvent(new Event('scroll')); measure('밀림');
    keyboard.height = 1200; window.dispatchEvent(new Event('resize')); measure('자판 내려감');
  }, () => { page.fomsUiZoom = () => 1.3; });
  expect(heights.slice(3)).toEqual(['385px', '308px', '0px']);
});

test('배율 함수가 없으면 나누지 않고, 자판 높이를 못 재는 브라우저에서는 적지 않는다', async () => {
  await same(pair, (stage) => look(stage, '처음'), () => put(window, 'visualViewport', () => undefined));
  expect(root.style.getPropertyValue('--foms-keyboard-h')).toBe('');
});
