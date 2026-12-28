import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { need, plainHtml, textOf } from '../support/screen';
import { activeHome, expectSame, HOMES, openPanels, shownHomes, TODAY } from './tablet-support';
import type { Home, World } from './tablet-support';

const chip = (range: string): string => `[data-cwork-range="${range}"]`;
const card = (id: string): string => `.foms-cwork-card[data-order-id="${id}"]`;

test('화면 틀에 스크립트가 찾는 자리가 모두 있다', () => {
  const screen = document.createElement('div');
  screen.innerHTML = plainHtml(readFileSync('templates/construction_home/tablet/work.html', 'utf8'));
  for (const selector of [
    '.foms-construction-workmode[data-cwork-today][data-cwork-mode]', '.foms-cwork-timeline .foms-cwork-back', '.foms-cwork-chip.is-active[data-cwork-range]',
    '.foms-cwork-card[data-order-id][data-cwork-date]', '[data-cwork-count]', '[data-cwork-empty] [data-cwork-empty-title]', '[data-cwork-empty-hint]',
    '[data-cwork-viewer-empty]', '[data-cwork-confirm]', '.foms-cwork-viewer__panel[data-cwork-panel] [data-cwork-stage-img][data-cwork-active-idx]',
    '.foms-cwork-sheet-chip[data-cwork-sheet-idx]', '.foms-cwork-drawings [data-foms-erp-attachment-view-url]', '[data-cwork-fail][data-order-id]',
  ]) need(screen, selector);
});

test.each([
  ['today', ['12', '13'], '12'],
  ['tomorrow', ['14'], '14'],
  ['week', ['12', '13', '14', '15'], '12'],
  ['all', ['11', '12', '13', '14', '15', '16', '17'], '12'],
])('기간 단추(%s)를 누르면 그 기간의 집만 보이고 집 수를 고친다', async (range, homes, active) => {
  const { prevented } = await expectSame(async (world) => {
    expect(shownHomes(world)).toEqual(['12', '13']);
    await world.tap(chip(range));
    expect(shownHomes(world)).toEqual(homes);
    expect(textOf(world.root, '[data-cwork-count]')).toBe(String(homes.length));
    expect(activeHome(world)).toBe(active);
    expect(openPanels(world)).toEqual([active, active]);
  });
  expect(prevented).toEqual([true]);
});

test('켜져 있던 집이 그대로 보이면 그 집을 두고, 가려지면 첫 집을 켠다', async () => {
  await expectSame(async (world) => {
    await world.tap(card('13'));
    await world.tap(chip('week'));
    expect(activeHome(world)).toBe('13');
    await world.tap(chip('tomorrow'));
    expect(activeHome(world)).toBe('14');
    await world.tap(chip('today'));
    expect(activeHome(world)).toBe('12');
  });
});

const only = (...dates: string[]): Home[] => dates.map((date, i) => ({ id: String(20 + i), date }));

test.each<[string, Home[], string, string, string]>([
  ['오늘 집이 없음', only('2026-12-17', '2026-12-20', ''), 'today', '오늘 시공 일정이 없습니다', '내일 1건 · 주간 2건 · 일정 미정 1건'],
  ['내일 집이 없음', only(TODAY, '2026-12-22', '아직'), 'tomorrow', '내일 시공 일정이 없습니다', '오늘 1건 · 주간 2건 · 일정 미정 1건'],
  ['이번 주 집이 없음', only('2026-12-15', '2026-12-23'), 'week', '이번 주 시공 일정이 없습니다', ''],
  ['집이 하나도 없음', [], 'all', '표시할 시공 건이 없습니다', ''],
])('보일 집이 없으면 다른 기간의 집 수를 알려 준다: %s', async (_, homes, range, title, hint) => {
  await expectSame(async (world) => {
    await world.tap(chip(range));
    expect(textOf(world.root, '[data-cwork-empty-title]')).toBe(title);
    expect(textOf(world.root, '[data-cwork-empty-hint]')).toBe(hint);
    expect(need(world.root, '[data-cwork-empty]').hidden).toBe(false);
    expect(need(world.root, '[data-cwork-viewer-empty]').hidden).toBe(false);
    expect(openPanels(world)).toEqual([]);
    await world.tap(chip('all'));
    world.keep();
    await world.tap(chip(range));
  }, { homes, active: '20' });
});

test.each(['', '2026-13-01', '오늘'])('서버가 적은 오늘이 "%s" 이면 전체에서만 집이 보인다', async (today) => {
  await expectSame(async (world) => {
    expect(shownHomes(world)).toEqual([]);
    expect(textOf(world.root, '[data-cwork-empty-hint]')).toBe('');
    await world.tap(chip('all'));
    expect(shownHomes(world)).toHaveLength(HOMES.length);
  }, { today });
});

test.each(['2026-12-32', '2026-00-16', '2026-12-00', ' 2026-12-16 ', '2026-12-16T09:00', '26-12-16', '2026-02-31'])('집에 적힌 날이 "%s" 여도 옛 화면과 똑같이 가른다', async (date) => {
  await expectSame(async (world) => {
    for (const range of ['tomorrow', 'week', 'all', 'today']) {
      await world.tap(chip(range));
      world.keep();
    }
  }, { homes: only(date, '2027-03-03') });
});

test('집을 누르면 그 집의 도면과 확인 칸으로 바뀐다', async () => {
  const { prevented } = await expectSame(async (world) => {
    await world.tap(`${card('13')} span`);
    expect(activeHome(world)).toBe('13');
    expect(openPanels(world)).toEqual(['13', '13']);
  });
  expect(prevented).toEqual([false]);
});

const allTaps = async (world: World): Promise<void> => {
  for (const selector of [card('13'), chip('all'), '[data-cwork-stage-img]', '[data-cwork-sheet-idx="2"]', '[data-cwork-fail]']) await world.tap(selector);
  await world.key('[data-cwork-stage-img]', 'Enter');
};

test('태블릿 가로가 아니면 눌러도 움직이지 않지만 오늘 집만 걸러 보인다', async () => {
  const { prevented, opened, alerts } = await expectSame(async (world) => {
    world.device.wide = false;
    await allTaps(world);
    expect(activeHome(world)).toBe('12');
    expect(shownHomes(world)).toEqual(['12', '13']);
  });
  expect(prevented).toEqual(Array(6).fill(false));
  expect([opened, alerts]).toEqual([[], []]);
});

test('태블릿 CSS 가 실리기 전에는 움직이지 않고, 한 번 실린 뒤로는 화면을 옮겨도 다시 보지 않는다', async () => {
  await expectSame(async (world) => {
    world.device.ready = false;
    await world.tap(card('13'));
    expect(activeHome(world)).toBe('12');
    world.device.ready = true;
    await world.tap(card('13'));
    expect(activeHome(world)).toBe('13');
    world.device.ready = false;
    await world.leave();
    await world.comeBack();
    await world.tap(card('13'));
    expect(activeHome(world)).toBe('13');
  });
});

test('화면은 그대로인 채 갈아 끼웠다는 신호가 오면 켜져 있는 기간으로 다시 거른다', async () => {
  await expectSame(async (world) => {
    await world.tap(chip('week'));
    for (const each of world.root.querySelectorAll<HTMLElement>('.foms-cwork-card')) each.hidden = false;
    await world.signal();
    expect(shownHomes(world)).toEqual(['12', '13', '14', '15']);
  });
});

test('작업 화면이 없는 첫 화면에서는 아무 일도 하지 않는다', async () => {
  await expectSame(async (world) => { await world.signal(); }, { first: true });
});

/** 목록 칸과 켜진 집의 자리를 정한다. 시험용 브라우저는 자리를 재지 못한다. */
const place = (cardTop: number, scrollTop: number, { zoom = 1, height = 400 } = {}) => (root: HTMLElement): void => {
  const list = need(root, '.foms-cwork-timeline');
  const active = need(root, '.foms-cwork-card.is-active');
  if (zoom !== 1) document.documentElement.setAttribute('data-foms-ui-zoom', String(zoom));
  Reflect.set(window, 'fomsUiZoom', () => zoom);
  Object.defineProperty(list, 'clientHeight', { value: height });
  Object.defineProperty(need(root, '.foms-cwork-back'), 'offsetHeight', { value: 50 });
  Object.defineProperty(active, 'offsetHeight', { value: 80 });
  list.scrollTop = scrollTop;
  list.getBoundingClientRect = () => ({ top: 100 }) as DOMRect;
  active.getBoundingClientRect = () => ({ top: 100 + (cardTop - scrollTop) * zoom }) as DOMRect;
};

test.each<[string, number, number, object, number]>([
  ['아래로 벗어난 집', 700, 0, {}, 642],
  ['1px 만 벗어난 집', 321, 0, {}, 263],
  ['딱 맞게 보이는 집', 320, 0, {}, 0],
  ['위로 벗어난 집', 149, 100, {}, 91],
  ['돌아가기 줄 바로 아래의 집', 150, 100, {}, 100],
  ['맨 위의 집', 20, 100, {}, 0],
  ['화면 크기 80% 에서 벗어난 집', 700, 0, { zoom: 0.8 }, 642],
  ['화면에 안 보이는 목록', 700, 0, { height: 0 }, 0],
])('집을 눌러 들어오면 목록만 밀어 그 집을 보인다: %s', async (_, cardTop, scrollTop, size, expected) => {
  const { scrolls } = await expectSame(async () => undefined, { mode: 'detail', prepare: place(cardTop, scrollTop, size) });
  expect(scrolls[0]).toBe(expected);
});
