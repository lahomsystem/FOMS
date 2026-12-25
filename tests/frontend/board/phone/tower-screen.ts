/** 휴대폰 현황판을 셸이 갈아 끼우는 것처럼 연다. */

import { onTestFinished } from 'vitest';
import calendarHtml from '../../../../templates/orders/partials/dashboard_mobile_tower_calendar.html?raw';
import towerHtml from '../../../../templates/orders/partials/dashboard_mobile_tower.html?raw';
import { json, startServer, type Server } from '../../support/server';
import { need, plainHtml, settled } from '../../support/screen';

export const MONTH = 'GET /erp/dashboard/field-calendar';
export const DAY = 'GET /erp/dashboard/field-ops';
export const COLORS = 'GET /erp/dashboard/calendar-colors';
export const SAVE_COLORS = 'POST /erp/dashboard/calendar-colors';

export const SHEET = '[data-foms-day-ops]';
export const COLORS_SHEET = '[data-foms-colors-sheet]';

export function swapped(): void {
  document.dispatchEvent(new Event('foms:main-content-swapped'));
}

/** 6월 달력. 6월 30일과 7월 1일 칸이 있다. */
export function calendarOf(month: string): string {
  const box = document.createElement('div');
  box.innerHTML = plainHtml(calendarHtml);
  need(box, '[data-foms-cal]').dataset.month = month;
  const [last, next] = box.querySelectorAll<HTMLButtonElement>('.foms-tower__cal-arrow');
  last!.disabled = true;
  next!.disabled = false;
  next!.dataset.fomsCalMonth = '2026-07';
  const cell = need(box, '[data-foms-day-tile]');
  const nextCell = cell.cloneNode(true) as HTMLElement;
  cell.dataset.iso = '2026-06-30';
  nextCell.dataset.iso = '2026-07-01';
  cell.after(nextCell);
  return box.innerHTML;
}

function build(mine: boolean): HTMLElement {
  const box = document.createElement('div');
  box.innerHTML = plainHtml(towerHtml);
  const root = need(box, '[data-foms-tower]');
  const calendar = need(root, '[data-foms-cal-root]');
  calendar.innerHTML = calendarOf('2026-06');
  // 주소는 서버가 채운다. 비어 있으면 스크립트가 아는 주소로 묻는다.
  calendar.dataset.fomsCalEndpoint = '';
  const sheet = need(root, SHEET);
  Object.assign(sheet.dataset, { fomsDayEndpoint: '', dayIso: '2026-06-15', towerMine: mine ? '1' : '0' });
  need(root, COLORS_SHEET).dataset.fomsColorsEndpoint = '';
  need(root, '.foms-tower__today-btn').dataset.iso = '2026-06-15';
  return root;
}

export function dayAnswer(more: object = {}): object {
  return {
    success: true,
    data: {
      html: '<p>현장 목록</p>', label: '6월 30일 (화)', is_today: false, amount_label: '500만원',
      queue_href: '/erp/dashboard?date=2026-06-30', count: 4, measure_count: 0, construction_count: 3, as_count: 1, ...more,
    },
  };
}

export async function openTower({ mine = false } = {}): Promise<{ root: HTMLElement; server: Server }> {
  const server = startServer();
  server.on(DAY, () => json(dayAnswer()));
  server.on(MONTH, ({ query }) => json({ success: true, data: { html: calendarOf(query.month || '2026-06') } }));
  server.on(COLORS, () => json({ success: true, data: { version: 7, colors: { yellow_from: 500, pink_from: null, enabled: true } } }));
  const root = build(mine);
  document.body.append(root);
  onTestFinished(() => { leave(root); });
  await import('../../../../frontend/board/phone/start');
  swapped();
  await settled();
  return { root, server };
}

/** 현황판이 없는 화면으로 옮긴다. */
export function leave(root: HTMLElement): void {
  root.remove();
  swapped();
}
