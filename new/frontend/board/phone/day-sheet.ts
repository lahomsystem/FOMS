/** 그날 현장 시트. 하루씩 넘기고 현장 종류로 거른다. */
import { markActiveCell } from './calendar';
import { getJson, warn } from './load';
import { mineQuery, type Tower } from './tower';

interface DayAnswer {
  html: string;
  label?: string;
  is_today?: boolean;
  amount_label?: string;
  queue_href?: string;
  count: number;
  measure_count?: number;
  construction_count?: number;
  as_count?: number;
}

function shiftIso(iso: string, days: number): string {
  const parts = iso.split('-');
  const d = new Date(Date.UTC(+parts[0]!, +parts[1]! - 1, +parts[2]! + days));
  return d.toISOString().slice(0, 10);
}

function setTabActive(sheet: HTMLElement, field: string): void {
  sheet.querySelectorAll('[data-foms-day-tab]').forEach(function (tab) {
    const on = tab.getAttribute('data-foms-day-tab') === field;
    tab.classList.toggle('is-active', on);
    tab.setAttribute('aria-selected', on ? 'true' : 'false');
  });
}

function setCounts(sheet: HTMLElement, data: DayAnswer): void {
  const counts = new Map([
    ['all', data.count],
    ['measure', data.measure_count],
    ['construction', data.construction_count],
    ['as', data.as_count],
  ]);
  sheet.querySelectorAll('[data-foms-tabcount]').forEach(function (span) {
    const count = counts.get(span.getAttribute('data-foms-tabcount') || '');
    if (count != null) {
      span.textContent = String(count);
    }
  });
}

/** 받은 글이 비었으면 보이던 글을 그대로 둔다. */
function setText(sheet: HTMLElement, selector: string, text: string | undefined): void {
  const place = sheet.querySelector(selector);
  if (place && text) {
    place.textContent = text;
  }
}

function setQueueLink(sheet: HTMLElement, { queue_href: href, count }: DayAnswer): void {
  const link = sheet.querySelector('[data-foms-day-queue]');
  if (link && href) {
    link.setAttribute('href', href);
    link.textContent = '작업 목록에서 ' + count + '건 보기 →';
  }
}

function listOf(sheet: HTMLElement): HTMLElement | null {
  return sheet.querySelector<HTMLElement>('[data-foms-day-ops-list]');
}

function showDay(sheet: HTMLElement, data: DayAnswer): void {
  const list = listOf(sheet);
  if (list) {
    list.innerHTML = data.html;
    list.scrollTop = 0;
  }
  setText(sheet, '[data-foms-day-title]', data.label);
  const todayBadge = sheet.querySelector<HTMLElement>('[data-foms-day-today]');
  if (todayBadge) {
    todayBadge.hidden = !data.is_today;
  }
  setText(sheet, '[data-foms-day-amount]', data.amount_label);
  setQueueLink(sheet, data);
  setCounts(sheet, data);
}

export async function loadDay(tower: Tower): Promise<void> {
  const { sheet } = tower;
  const url = (sheet.getAttribute('data-foms-day-endpoint') || '/erp/dashboard/field-ops')
    + '?date=' + encodeURIComponent(tower.iso)
    + '&field=' + encodeURIComponent(tower.field)
    + mineQuery(tower);
  tower.seq += 1;
  const seq = tower.seq;
  const list = listOf(sheet);
  list?.classList.add('is-loading');
  try {
    const data = await getJson<DayAnswer>(url);
    if (seq === tower.seq) {
      showDay(sheet, data);
    }
  } catch {
    warn(url);
  } finally {
    if (seq === tower.seq) {
      list?.classList.remove('is-loading');
    }
  }
}

export function openSheet(tower: Tower, iso: string, opener: HTMLElement): void {
  const { sheet } = tower;
  tower.iso = iso;
  tower.field = 'all';
  tower.opener = opener;
  setTabActive(sheet, 'all');
  sheet.hidden = false;
  document.body.classList.add('foms-tower-sheet-open');
  markActiveCell(tower);
  void loadDay(tower);
  sheet.querySelector<HTMLElement>('.foms-tower__sheet-icon[data-foms-sheet-close]')?.focus();
}

export function closeSheet(tower: Tower): void {
  if (tower.sheet.hidden) {
    return;
  }
  tower.sheet.hidden = true;
  document.body.classList.remove('foms-tower-sheet-open');
  markActiveCell(tower);
  if (tower.opener && tower.opener.isConnected) {
    tower.opener.focus();
  }
}

export function stepDay(tower: Tower, days: number): void {
  tower.iso = shiftIso(tower.iso, days);
  markActiveCell(tower);
  void loadDay(tower);
}

export function pickField(tower: Tower, field: string): void {
  tower.field = field;
  setTabActive(tower.sheet, field);
  void loadDay(tower);
}
