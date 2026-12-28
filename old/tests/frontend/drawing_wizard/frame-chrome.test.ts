/** 떠 있는 막대의 자리와 '도구' 메뉴, 머리 줄. */
import { expect, test, vi } from 'vitest';
import type * as Appbar from '../../../frontend/drawing_wizard/frame/appbar';
import type * as Chrome from '../../../frontend/drawing_wizard/frame/chrome';
import { dice, pickOne } from '../drawing_detail/document';
import { html, place, press, sameFrame, type Scene } from './frame-kit';
import { answered } from './old-wizard';

interface Both { chrome: typeof Chrome; appbar: typeof Appbar }

function sameBars(act: (both: Both, scene: Scene) => Promise<unknown[]> | unknown[], prepare?: (scene: Scene) => void): Promise<string[]> {
  let made: Both | null = null;
  return sameFrame({
    old: ['wizard-chrome', 'wizard-appbar'], prepare,
    start: async () => { made = { chrome: await import('../../../frontend/drawing_wizard/frame/chrome'), appbar: await import('../../../frontend/drawing_wizard/frame/appbar') }; },
  }, (scene) => act(made ?? { chrome: Reflect.get(window, 'FomsWizardChrome') as typeof Chrome, appbar: Reflect.get(window, 'FomsWizardAppbar') as typeof Appbar }, scene));
}

const byId = (id: string): HTMLElement => document.getElementById(id)!;
const keydown = (key: string): KeyboardEvent => new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });

test('알림 시간과 막대 자리', async () => {
  const roll = dice(3), near = (): number => Math.floor(roll() * 900) - 100;
  const box = (): Chrome.Bounds => { const left = near(), top = near(); return { left, top, right: left + near(), bottom: top + near() }; };
  const cases = Array.from({ length: 400 }, () => ({ base: box(), covers: [box(), null, box()], anchor: box(), bar: { w: near() + 100, h: Math.floor(roll() * 80) }, lift: pickOne(roll, [0, 24, undefined]) }));
  await sameBars(({ chrome, appbar }) => [
    ...[null, undefined, '', '가'.repeat(25), '가'.repeat(26), '가'.repeat(300), 5].map((text) => chrome.toastMs(text)),
    ...cases.flatMap((one) => [chrome.shrinkBounds(one.base, one.covers), chrome.placeBar(one.anchor, one.bar, one.base, one.lift), appbar.menuLeft(one.base.left, one.bar.w, 700)]),
    chrome.shrinkBounds(cases[0]!.base, null),
  ]);
});

test('떠 있는 막대는 보이는 그림판 안에 놓는다', async () => {
  const seen = await sameBars(({ chrome }) => {
    const add = (): HTMLElement => document.body.appendChild(document.createElement('div')), canvas = add(), bar = add(), cover = add(), shut = add();
    place(canvas, 100, -50, 700, 900); place(cover, 90, 0, 210, 900); place(shut, 500, 0, 600, 900);
    shut.hidden = true;
    Object.entries({ clientLeft: 2, clientTop: 3, clientWidth: 680 }).forEach(([name, value]) => { Object.defineProperty(canvas, name, { value }); });
    Object.defineProperty(bar, 'offsetWidth', { value: 220 }); Object.defineProperty(bar, 'offsetHeight', { value: 40 });
    const spots = [{ left: 0, top: 300, bottom: 400 }, { left: 900, top: 20, bottom: 60 }, { left: 350, top: 10, bottom: 890 }].map((anchor) => { chrome.placeFloating(bar, anchor, 24, canvas, [cover, shut, null]); return bar.style.cssText; });
    chrome.placeFloating(null, { left: 0, top: 0, bottom: 0 }, 0, canvas);
    chrome.placeFloating(bar, { left: 5, top: 200, bottom: 210 }, 0, null);
    return [...spots, bar.style.cssText, chrome.visibleCanvas(canvas, [cover]), chrome.visibleCanvas(null)];
  });
  expect(seen[0]).toContain('left: 308px');
});

/** 크기가 바뀌었다고 알리는 일을 손으로 부른다. */
function watchSizes({ note }: Scene): { fire(): void } {
  const calls: (() => void)[] = [];
  vi.stubGlobal('ResizeObserver', class {
    constructor(call: () => void) { calls.push(call); }
    observe(el: Element): void { note('크기를 본다', el.className); }
  });
  return { fire: () => { calls.forEach((call) => { call(); }); } };
}

test('그림판 크기가 바뀌거나 덮는 칸이 열리면 다시 놓는다', async () => {
  let sizes = { fire: (): void => undefined };
  const seen = await sameBars(async ({ chrome }, { note }) => {
    const cover = document.body.appendChild(document.createElement('div'));
    chrome.watchLayout(() => { note('다시'); }, byId('dws-stage'), [cover, null]);
    chrome.watchLayout(() => { note('없음'); }, null);
    sizes.fire();
    cover.hidden = true; await answered();
    cover.title = '상관없음'; await answered();
    return [];
  }, (scene) => { sizes = watchSizes(scene); });
  expect(seen.filter((line) => line === '["다시"]')).toHaveLength(2);
});

test("'도구' 메뉴는 원래 단추의 상태를 따르고 원래 단추를 누른다", async () => {
  await sameBars(async ({ chrome }, { note }) => {
    const menu = byId('dws-tools-menu'), items = [...menu.querySelectorAll<HTMLButtonElement>('[data-tools-for]')];
    const targets = items.map((item) => document.getElementById(item.dataset.toolsFor!) as HTMLButtonElement | null);
    targets.forEach((target, index) => { target?.addEventListener('click', () => { note('눌림', index); }); });
    targets[0]!.hidden = true; targets[1]!.classList.add('dws-disabled'); targets[2]!.disabled = true;
    targets[targets.length - 1]!.setAttribute('aria-expanded', 'true');
    const closeMenus = (): void => { note('닫음'); menu.hidden = true; };
    const steps: unknown[] = [chrome.initToolsMenu({ toggleMenu: (one) => { one.hidden = !one.hidden; }, closeMenus })];
    press('#dws-btn-tools');
    steps.push(menu.outerHTML, html('#dws-btn-tools'));
    targets[targets.length - 1]!.setAttribute('aria-expanded', 'false');
    chrome.syncToolsMenu(menu);
    steps.push(menu.outerHTML);
    items.forEach((item) => { item.disabled = false; item.click(); });
    steps.push(document.activeElement?.id, html('#dws-btn-tools'));
    menu.hidden = false; await answered();
    steps.push(html('#dws-btn-tools'));
    byId('dws-btn-tools').remove();
    return [...steps, chrome.initToolsMenu({ toggleMenu: () => undefined, closeMenus })];
  });
});

const MENUS = ['dws-tools-menu', 'dws-preset-menu', 'dws-shape-menu', 'dws-export-menu', 'dws-mt-preset-menu'];

test('Esc 는 열린 메뉴만 닫고, 위에 뜬 창이 있으면 그쪽에 맡긴다', async () => {
  const seen = await sameBars(({ appbar }, { note }) => {
    const closeMenus = (): void => { note('닫음'); MENUS.forEach((id) => { byId(id).hidden = true; }); };
    appbar.init({ closeMenus });
    document.addEventListener('keydown', (event) => { note('마법사까지', event.key, event.defaultPrevented); });
    const steps: unknown[] = [];
    const tap = (key: string): void => { const event = keydown(key); (document.activeElement ?? document.body).dispatchEvent(event); steps.push([key, event.defaultPrevented, document.activeElement?.id]); };
    tap('Escape');
    MENUS.forEach((id) => { byId(id).hidden = false; tap('Enter'); tap('Escape'); });
    byId('dws-shape-menu').hidden = false; tap('Esc');
    const field = document.body.appendChild(document.createElement('textarea'));
    field.id = '글칸'; field.focus();
    byId('dws-mt-preset-menu').hidden = false; tap('Escape');
    byId('dws-tools-menu').hidden = false; byId('dws-help').hidden = false; tap('Escape');
    byId('dws-help').hidden = true; tap('Escape');
    return steps;
  });
  expect(seen[2]).toContain('true');
});

/** 이름을 접을수록 좁아지는 머리 줄. `room` 은 화면 폭이다. */
function giveWidths(room: { now: number }): void {
  const bar = document.querySelector<HTMLElement>('.dws-appbar')!, right = bar.querySelector('.dws-appbar-right')!, wrap = bar.querySelector('.dws-appbar-titlewrap')!;
  const tools = (): number => ({ all: 900, two: 700, none: 500 })[bar.getAttribute('data-seg-names') ?? 'all'] ?? 900;
  const spare = (): number => Math.max(0, room.now - tools() - 200);
  const at = (el: Element, rect: () => DOMRect): void => { vi.spyOn(el, 'getBoundingClientRect').mockImplementation(rect); };
  at(bar, () => new DOMRect(0, 0, room.now, 40));
  at(right, () => new DOMRect(Math.max(tools(), room.now - 200 - spare() / 2), 0, 200 + spare() / 2, 40));
  [...right.children].forEach((kid, index) => { at(kid, () => new DOMRect(right.getBoundingClientRect().left + index * 2, 0, index ? 30 : 0, 30)); });
  Object.defineProperty(wrap, 'clientWidth', { configurable: true, get: () => Math.min(150, Math.max(20, room.now - tools() - 180)) });
  vi.spyOn(Range.prototype, 'getBoundingClientRect').mockImplementation(function (this: Range) { return new DOMRect(0, 0, (this.startContainer as Element).className.includes('sub') ? 130.4 : 61.2, 20); });
}

test('자리가 모자라면 도구 이름을 접고, 넉넉해지면 다시 편다', async () => {
  let sizes = { fire: (): void => undefined };
  const seen = await sameBars(async ({ appbar }, { note }) => {
    const bar = document.querySelector<HTMLElement>('.dws-appbar')!, room = { now: 1600 }, steps: unknown[] = [];
    bar.style.display = 'grid';
    giveWidths(room);
    const set = vi.spyOn(bar, 'setAttribute').mockImplementation(function (this: HTMLElement, name: string, value: string) { note(name, value); Element.prototype.setAttribute.call(this, name, value); });
    appbar.init({ closeMenus: () => undefined });
    for (const width of [1600, 1170, 1160, 1140, 1100, 1140, 1150, 1160, 1175, 960, 930, 900, 880, 700, 690, 720, 950, 965, 1200, 2000]) {
      room.now = width;
      window.dispatchEvent(new Event('resize')); sizes.fire();
      vi.advanceTimersByTime(20);
      steps.push([width, bar.getAttribute('data-seg-names'), bar.style.cssText]);
    }
    bar.querySelector('.dws-appbar-sub')!.textContent = '홍길동';
    await answered(); vi.advanceTimersByTime(20);
    steps.push(appbar.fitLeft(bar), appbar.fitSegNames(bar));
    set.mockRestore();
    bar.querySelector('.dws-appbar-titlewrap')!.remove();
    steps.push(appbar.fitLeft(bar), appbar.fitSegNames(bar));
    bar.style.display = 'flex';
    return [...steps, appbar.fitSegNames(bar), bar.style.cssText, bar.getAttribute('data-seg-names')];
  }, (scene) => { sizes = watchSizes(scene); });
  ['all', 'two', 'none'].forEach((step) => { expect(seen.join()).toContain(`"${step}",`); });
});

test('좁은 화면의 메뉴는 단추 아래에 놓고, 줄을 밀거나 창이 바뀌면 따라간다', async () => {
  const seen = await sameBars(async ({ appbar }) => {
    const menu = byId('dws-export-menu'), button = menu.parentElement!.querySelector('button')!, steps: string[] = [];
    let left = 40;
    vi.spyOn(button, 'getBoundingClientRect').mockImplementation(() => new DOMRect(left, 0, 60, 30));
    Object.defineProperty(menu, 'offsetWidth', { value: 200 });
    appbar.init({ closeMenus: () => undefined });
    const show = async (): Promise<void> => { await answered(); vi.advanceTimersByTime(20); steps.push(menu.style.cssText); };
    menu.hidden = false; await show();
    menu.style.position = 'fixed'; menu.hidden = true; await show();
    menu.hidden = false; await show();
    left = 5000; document.querySelector('.dws-appbar')!.dispatchEvent(new Event('scroll')); await show();
    left = 300; window.dispatchEvent(new Event('resize')); await show();
    menu.hidden = true; await show();
    return steps;
  });
  expect(seen[2]).toContain('left: 40px');
});

test('머리 줄이 없어도 멈추지 않는다', async () => {
  await sameBars(({ appbar }) => {
    document.querySelector('.dws-appbar')!.remove();
    appbar.init({ closeMenus: () => undefined });
    window.dispatchEvent(new Event('resize')); vi.advanceTimersByTime(20);
    return [];
  });
});
