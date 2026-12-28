/** 이름판을 열고 닫는다. */
import { afterEach, expect, it, vi } from 'vitest';
import { act, nameOf, pcTable, phone, tablet, textIn } from '../item-workers/scenes';
import type { Row } from '../item-workers/scenes';
import type { Seen, Watch } from '../watched';
import { CELL, INPUT, OURS, grid, key, swap, tap, useNameBoardScreens } from './scenes';

const play = useNameBoardScreens();
const PANEL = '.foms-ship-names';
const ROWS: Row[] = [['a', '붙박이장', 10, ['김철수']], ['b', '화장대', 4.5, ['김철수']]];

const has = (html: string | undefined, selector: string): boolean => textIn(html, selector) !== '(없음)';
const lastStep = ({ steps }: Seen): string | undefined => steps[steps.length - 1];
const openFirst = (watch: Watch): Promise<void> => tap(watch, '#cell-1');

it('시공자 칸을 누르면 이름과 건수를 적은 판이 열린다', async () => {
  const seen = await play(grid(['김철수']), openFirst);
  expect(textIn(seen.html, '.foms-ship-names__title')).toBe('홍길동 & 가족');
  expect(textIn(seen.html, `${nameOf('김철수')}.is-on small`)).toBe('1건 · 2.0자');
  expect(textIn(seen.html, `${nameOf('이영희')} .is-over`)).toBe('1건 · 6.0자');
  expect(textIn(seen.html, `${nameOf('홍길동')}[disabled] small`)).toBe('쉼');
  expect(seen.calls).toContainEqual(['tap', '#cell-1', false, true]);
});

it('외주와 협력사는 아래 묶음에 따로 보이고, 그런 사람이 없으면 묶음도 없다', async () => {
  const seen = await play(grid(['외주 갑']), openFirst);
  expect(textIn(seen.html, '[data-ship-our-head]')).toBe('우리 시공자 12-16 건수 · 자수');
  expect(textIn(seen.html, `[data-ship-sep-group] ${nameOf('협력사 을')} [data-sep-kind="partner"]`)).toBe('협력사 시공');
  const ours = await play(grid([], { people: OURS }), openFirst);
  expect(has(ours.html, '[data-ship-our-head]')).toBe(false);
});

it('AS 줄은 AS 기사를 앞에 두고, 시공 줄은 이미 든 AS 기사만 보인다', async () => {
  const as = await play(grid(['외주 갑'], { more: 'data-is-as="1"' }), openFirst);
  expect(textIn(as.html, `${PANEL}__grid button b`)).toBe('기사 "가" <1>');
  expect(has(as.html, '[data-ship-sep-group]')).toBe(false);
  await play(grid(['기사 "가" <1>']), openFirst);
});

it.each([['1', '잔금 완료'], ['0', '아직 잔금 확인이 안 된 주문입니다']])('잔금 표시가 %s 이면 판 위에 "%s" 라고 알린다', async (pay, text) => {
  const seen = await play(grid([], { around: `data-ship-pay="${pay}"` }), openFirst);
  expect(textIn(seen.html, '.ship-pop-pay')).toBe(text);
});

it.each([
  ['고칠 수 없는 직원이면', grid([], { can: 'false' }), false],
  ['이름판 자료가 목록이 아니면', grid([], { people: { a: 1 } }), true],
  ['이름판 자료가 비었으면', grid([], { people: null }), true],
  ['칸의 이름이 목록이 아니면', grid({ a: 1 }), true],
  ['칸에 빈 이름이 있으면', grid(['', null, ' 김철수 ']), true],
  ['날짜가 없으면', grid([]).replace('2026-12-16', ''), true],
])('%s 옛 화면과 같게 연다', async (_, markup, opens) => {
  expect(has((await play(markup, openFirst)).html, PANEL)).toBe(opens);
});

it.each([[true, false], [false, true]])('마우스를 쓰는 넓은 화면(%s)이면 직접 쓰는 칸을 열어 둔다', async (matches, hidden) => {
  vi.stubGlobal('matchMedia', () => ({ matches }));
  const seen = await play(grid([]), openFirst);
  expect(has(seen.html, `${PANEL}__write[hidden]`)).toBe(hidden);
});

it('바깥을 누르면 판만 닫고, 다른 칸을 누르면 그 칸의 판으로 바뀌고, 같은 칸이면 닫힌다', async () => {
  const seen = await play(grid(['김철수']), async (watch) => {
    await openFirst(watch);
    await tap(watch, '#outside');
    await openFirst(watch);
    await tap(watch, '#cell-2');
    await tap(watch, '#cell-2');
    await tap(watch, '#outside');
  });
  expect(seen.steps.map((html) => has(html, PANEL))).toEqual([false, true, false, true, true, false, false]);
  expect(has(seen.steps[4], '#cell-2.is-open')).toBe(true);
  expect(seen.calls.filter(([, selector]) => selector === '#outside')).toEqual([['tap', '#outside', false, true], ['tap', '#outside', true, false]]);
});

it('Esc 와 닫기 단추로 닫고, 판이 없을 때의 키는 그대로 보낸다', async () => {
  const seen = await play(grid([]), async (watch) => {
    await key(watch, 'Escape');
    await openFirst(watch);
    await key(watch, 'a');
    await key(watch, 'Enter');
    await key(watch, 'Escape');
    await openFirst(watch);
    await tap(watch, act('close'));
  });
  expect(seen.calls.filter(([kind]) => kind === 'key')).toEqual([
    ['key', 'Escape', true, false], ['key', 'a', true, false], ['key', 'Enter', true, false], ['key', 'Escape', false, false],
  ]);
  expect(has(lastStep(seen), PANEL)).toBe(false);
});

it('직접 쓰기를 누르면 칸이 열리고 글자를 받을 준비를 한다', async () => {
  const seen = await play(grid([]), async (watch) => {
    await openFirst(watch);
    await tap(watch, act('write'));
    watch.note('focused', document.activeElement === watch.find(INPUT));
    await tap(watch, `${PANEL}__title`);
  });
  expect(seen.calls).toContainEqual(['focused', true]);
});

afterEach(() => { document.documentElement.removeAttribute('data-foms-ui-zoom'); });

/** 칸과 판의 자리를 정해 준다. */
function layOut(top: () => number): void {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: Element) {
    return this.matches(PANEL) ? new DOMRect(0, 0, 300, 200) : new DOMRect(500, top(), 80, 40);
  });
}

it('화면을 굴리거나 크기를 바꾸면 판이 칸을 따라가고, 판 안을 굴릴 때는 그대로 있다', async () => {
  const styles = (html: string): string => /<div class="foms-ship-names"[^>]*style="([^"]*)"/.exec(html)?.[1] ?? '';
  let top = 100;
  layOut(() => top);
  const seen = await play(grid([]), async (watch) => {
    document.documentElement.setAttribute('data-foms-ui-zoom', '1.25');
    Object.assign(window, { fomsUiZoom: () => 1.25 });
    top = 100;
    await openFirst(watch);
    top = 150;
    await watch.step(() => watch.find(`${PANEL}__grid`).dispatchEvent(new Event('scroll')));
    await watch.step(() => watch.find('#outside').dispatchEvent(new Event('scroll')));
    top = 200;
    await watch.step(() => window.dispatchEvent(new Event('resize')));
    await watch.step(() => document.dispatchEvent(new Event('scroll')));
  });
  const [, first, inside, scrolled, resized] = seen.steps.map(styles);
  expect(first).not.toBe('');
  expect(inside).toBe(first);
  expect(new Set([first, scrolled, resized]).size).toBe(3);
});

it('휴대폰 세부 창에서는 아래에서 올라오는 판이 열린다', async () => {
  const seen = await play(phone(ROWS), (watch) => tap(watch, CELL));
  expect(has(seen.html, `${PANEL}.is-sheet`)).toBe(true);
  expect(textIn(seen.html, `${PANEL}__title`)).toBe('홍길동 · 품목 2개');
});

it.each([['태블릿', tablet(ROWS)], ['PC', pcTable(ROWS)]])('%s: 품목 둘인 주문에서 판을 열었다 닫으면 처음 모습으로 돌아온다', async (_, markup) => {
  const seen = await play(markup, async (watch) => {
    await tap(watch, CELL);
    await tap(watch, act('close'));
  });
  expect(has(seen.steps[1], '.ship-iw-chks')).toBe(true);
  expect(seen.steps[2]).toBe(seen.steps[0]);
});

it('펼친 줄의 다른 품목을 누르면 줄이 접히고 판만 닫힌다', async () => {
  const seen = await play(tablet(ROWS), async (watch) => {
    await tap(watch, CELL);
    await tap(watch, '[data-item-index="1"]');
  });
  expect([has(seen.html, PANEL), has(seen.html, '.is-items')]).toEqual([false, false]);
});

it('화면이 바뀌면 판을 치우고, 새 화면에서 한 번만 열린다', async () => {
  const seen = await play(grid(['김철수']), async (watch) => {
    await openFirst(watch);
    await watch.step(() => swap(null));
    await watch.step(() => swap(grid(['이영희'])));
    await openFirst(watch);
    await watch.step(() => swap(grid([])));
    await openFirst(watch);
  });
  expect(seen.steps.map((html) => has(html, PANEL))).toEqual([false, true, false, false, true, false, true]);
  expect(seen.calls.filter(([kind]) => kind !== 'tap')).toEqual([]);
});
