/** 시공 달력에서 날짜를 누르면 그날 우리 회사 주문을 아래에서 올라오는 창에 보인다. 목록은 서버가 그 달 것을 날마다 `<template>` 으로 미리 싣는다. */

const DOW = ['일', '월', '화', '수', '목', '금', '토'];

function dayTitle(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number) as [number, number, number];
  return `${month}월 ${day}일 (${DOW[new Date(year, month - 1, day).getDay()]})`;
}

function find<T extends HTMLElement = HTMLElement>(sheet: HTMLElement, selector: string): T {
  return sheet.querySelector(selector) as T;
}

/** 그날 목록을 창에 옮기고 우리 회사 주문이 몇 건인지 돌려준다. 주문이 없는 날은 없다는 글을 옮긴다. */
function showOrders(sheet: HTMLElement, iso: string): number {
  const body = find(sheet, '[data-pp-day-body]');
  const list = document.querySelector<HTMLTemplateElement>(`template[data-pp-day-list="${iso}"]`)
    ?? document.querySelector<HTMLTemplateElement>('template[data-pp-day-empty]');
  body.textContent = '';
  if (list) body.append(list.content.cloneNode(true));
  body.scrollTop = 0;
  return body.querySelectorAll('.foms-tower__field').length;
}

function showDay(sheet: HTMLElement, tile: HTMLElement): void {
  const { iso, count, amount } = tile.dataset;
  const own = showOrders(sheet, iso!);
  find(sheet, '[data-pp-day-title]').textContent = dayTitle(iso!);
  find(sheet, '[data-pp-day-own]').textContent = String(own);
  find(sheet, '[data-pp-day-count]').textContent = count || '0';
  find(sheet, '[data-pp-day-amount]').textContent = amount ? `${amount}원` : '';
  find(sheet, '[data-pp-day-amount-wrap]').hidden = !amount;
  find(sheet, '[data-pp-day-today]').hidden = !tile.classList.contains('is-today');
}

/** 창을 여닫고 날을 넘긴다. 달력에 있는 날까지만 넘어간다. */
function daySheet(sheet: HTMLElement, tiles: HTMLElement[]) {
  let index = -1;
  let opener: HTMLElement | null = null;

  function show(next: number): void {
    const tile = tiles[next];
    if (!tile) return;
    index = next;
    showDay(sheet, tile);
    find<HTMLButtonElement>(sheet, '[data-pp-day-step="-1"]').disabled = index <= 0;
    find<HTMLButtonElement>(sheet, '[data-pp-day-step="1"]').disabled = index >= tiles.length - 1;
    tiles.forEach((each) => each.classList.toggle('is-active', each === tile));
  }

  function open(tile: HTMLElement): void {
    opener = tile;
    sheet.hidden = false;
    document.body.classList.add('foms-tower-sheet-open');
    show(tiles.indexOf(tile));
    find(sheet, '.foms-tower__sheet-icon[data-pp-sheet-close]').focus();
  }

  function close(): void {
    if (sheet.hidden) return;
    sheet.hidden = true;
    document.body.classList.remove('foms-tower-sheet-open');
    tiles.forEach((tile) => tile.classList.remove('is-active'));
    opener?.focus();
  }

  return { open, close, step: (by: number) => show(index + by) };
}

export function bindCalendar(): void {
  const cal = document.querySelector<HTMLElement>('[data-pp-cal]');
  const sheet = document.querySelector<HTMLElement>('[data-pp-day-sheet]');
  if (!cal || !sheet) return; // 걸러 본 목록에는 달력이 없다
  const tiles = Array.from(cal.querySelectorAll<HTMLElement>('[data-pp-day-tile]'));
  const days = daySheet(sheet, tiles);

  cal.addEventListener('click', (ev) => {
    const tile = (ev.target as Element).closest<HTMLElement>('[data-pp-day-tile]');
    if (tile) days.open(tile);
  });
  document.addEventListener('click', (ev) => {
    const button = (ev.target as Element).closest('[data-pp-day-open]');
    const tile = button && tiles.find((each) => each.dataset.iso === button.getAttribute('data-pp-day-open'));
    if (tile) days.open(tile);
  });
  sheet.addEventListener('click', (ev) => {
    const target = ev.target as Element;
    if (target.closest('[data-pp-sheet-close]')) { days.close(); return; }
    const step = target.closest('[data-pp-day-step]');
    if (step) days.step(Number(step.getAttribute('data-pp-day-step')));
  });
  document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') days.close(); });
}
