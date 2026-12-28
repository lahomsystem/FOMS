import { expect, onTestFinished, test } from 'vitest';
import { bindCalendar } from '../../../frontend/partner_portal/home/calendar';
import sheetHtml from '../../../templates/partner_portal/partials/calendar_day_sheet.html?raw';
import { need, plainHtml, press, textOf } from '../support/screen';

const FIRST = '[data-iso="2026-11-02"]';
const TODAY = '[data-iso="2026-11-03"]';
const LAST = '[data-iso="2026-11-04"]';
const SHEET = '[data-pp-day-sheet]';
const CLOSE = '.foms-tower__sheet-icon[data-pp-sheet-close]';
const PREV = '[data-pp-day-step="-1"]';
const NEXT = '[data-pp-day-step="1"]';

const TILES = `<div data-pp-cal>
  <button data-pp-day-tile data-iso="2026-11-02" data-count="4" data-amount="1,200,000"></button>
  <button data-pp-day-tile data-iso="2026-11-03" data-count="1" data-amount="" class="is-today"></button>
  <button data-pp-day-tile data-iso="2026-11-04" data-count="" data-amount=""></button>
  <i>빈 칸</i>
</div>`;
const LISTS = `
<template data-pp-day-list="2026-11-02"><div class="foms-tower__field">첫 주문</div><div class="foms-tower__field">둘째 주문</div></template>
<template data-pp-day-list="2026-11-03"><div class="foms-tower__field">오늘 주문</div></template>`;
const TODAY_LINKS = '<a data-pp-day-open="2026-11-03"></a><a data-pp-day-open="2026-12-25"></a>';

/** 날마다 하나씩 되풀이되는 목록은 시험 것으로 바꿔 끼운다. */
const sheet = plainHtml(sheetHtml.split('<template data-pp-day-list')[0]!);

function openHome(calendar = TILES): HTMLElement {
  const home = document.createElement('main');
  home.innerHTML = calendar + sheet + LISTS + TODAY_LINKS;
  document.body.append(home);
  onTestFinished(() => { home.remove(); document.body.className = ''; });
  bindCalendar();
  return home;
}

const isOpen = (home: HTMLElement) => !need(home, SHEET).hidden;
const isOff = (home: HTMLElement, selector: string) => need<HTMLButtonElement>(home, selector).disabled;

test('날짜를 누르면 그날 주문과 건수, 출고가를 보이고 닫기 단추로 초점을 옮긴다', async () => {
  const home = openHome();
  await press(home, FIRST);
  expect(isOpen(home)).toBe(true);
  expect(document.body.className).toBe('foms-tower-sheet-open');
  expect(textOf(home, '[data-pp-day-title]')).toBe('11월 2일 (월)');
  expect(textOf(home, '[data-pp-day-body]')).toBe('첫 주문둘째 주문');
  expect(textOf(home, '[data-pp-day-own]')).toBe('2');
  expect(textOf(home, '[data-pp-day-count]')).toBe('4');
  expect(textOf(home, '[data-pp-day-amount]')).toBe('1,200,000원');
  expect(need(home, '[data-pp-day-amount-wrap]').hidden).toBe(false);
  expect(need(home, '[data-pp-day-today]').hidden).toBe(true);
  expect(need(home, FIRST).className).toBe('is-active');
  expect(document.activeElement).toBe(need(home, CLOSE));
});

test('오늘이면 오늘이라고 알리고, 출고가가 없으면 그 자리를 감춘다', async () => {
  const home = openHome();
  await press(home, TODAY);
  expect(need(home, '[data-pp-day-today]').hidden).toBe(false);
  expect(need(home, '[data-pp-day-amount-wrap]').hidden).toBe(true);
});

test('우리 주문이 없는 날은 없다는 글과 0건을 보인다', async () => {
  const home = openHome();
  await press(home, LAST);
  expect(textOf(home, '[data-pp-day-body]')).toContain('시공 주문이 없습니다.');
  expect(textOf(home, '[data-pp-day-own]')).toBe('0');
  expect(textOf(home, '[data-pp-day-count]')).toBe('0');
});

test('앞날과 뒷날로 넘기고, 달력의 끝에서는 더 넘기지 못한다', async () => {
  const home = openHome();
  await press(home, FIRST);
  expect([isOff(home, PREV), isOff(home, NEXT)]).toEqual([true, false]);
  await press(home, NEXT);
  expect(textOf(home, '[data-pp-day-title]')).toBe('11월 3일 (화)');
  expect([isOff(home, PREV), isOff(home, NEXT)]).toEqual([false, false]);
  expect(Array.from(home.querySelectorAll('.is-active'))).toEqual([need(home, TODAY)]);
  await press(home, NEXT);
  expect([isOff(home, PREV), isOff(home, NEXT)]).toEqual([false, true]);
  await press(home, PREV);
  expect(textOf(home, '[data-pp-day-body]')).toBe('오늘 주문');
});

const closings: [string, (home: HTMLElement) => void][] = [
  ['닫기 단추', (home) => need(home, CLOSE).click()],
  ['창 바깥', (home) => need(home, '.foms-tower__sheet-backdrop').click()],
  ['Esc', () => { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); }],
];

test.each(closings)('%s 로 닫으면 누른 날짜로 초점을 되돌린다', async (_, close) => {
  const home = openHome();
  need(home, FIRST).click();
  await press(home, NEXT);
  close(home);
  expect(isOpen(home)).toBe(false);
  expect(document.body.className).toBe('');
  expect(home.querySelector('.is-active')).toBeNull();
  expect(document.activeElement).toBe(need(home, FIRST));
});

test('다른 글쇠나 창 안의 글로는 닫히지 않고, 닫힌 창에서 Esc 는 초점을 건드리지 않는다', async () => {
  const home = openHome();
  await press(home, FIRST);
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }));
  await press(home, '[data-pp-day-body]');
  expect(isOpen(home)).toBe(true);
  await press(home, CLOSE);
  need(home, TODAY).focus();
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  expect(document.activeElement).toBe(need(home, TODAY));
});

test('오늘 목록 단추는 달력에 있는 날만 연다', async () => {
  const home = openHome();
  await press(home, '[data-pp-day-open="2026-12-25"]');
  await press(home, '[data-pp-cal] i');
  expect(isOpen(home)).toBe(false);
  await press(home, '[data-pp-day-open="2026-11-03"]');
  expect(textOf(home, '[data-pp-day-title]')).toBe('11월 3일 (화)');
});

test('걸러 본 목록처럼 달력이 없는 화면에서는 아무것도 묶지 않는다', async () => {
  const home = openHome('');
  await press(home, '[data-pp-day-open="2026-11-03"]');
  expect(isOpen(home)).toBe(false);
});
