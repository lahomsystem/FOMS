/** 실측 현황 표를 연다: 담당자끼리 줄 세우기 · 오늘로 옮기기 · 줄 펼치기 · 칸 고치기. */

import { startCellEdit } from './cell-edit';
import { dismissManagerPicker } from './manager-picker';
import { apply } from './manager-rows';
import { loadManagers, noManagers } from './managers';
import { persistManualRows, recomputeManualAnchors, startManualRows } from './manual-rows';
import { startUndated } from './undated';

const FOCUS_WAIT_MS = 300;
const FOCUS_SHOWN_MS = 2500;

/** 고친 줄이 다시 줄을 선 뒤에도 보이게 한다. */
function keepInView(row: HTMLElement): void {
  window.requestAnimationFrame(() => {
    if (row.isConnected) row.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  });
}

/** 가장 가까운 굴러가는 칸만 굴려 가운데에 맞춘다. scrollIntoView 는 창 전체를 굴린다. */
function centerInScroller(el: HTMLElement): void {
  const canScroll = (overflow: string, whole: number, shown: number): boolean => /(auto|scroll)/.test(overflow) && whole > shown;
  for (let box = el.parentElement; box && box !== document.body; box = box.parentElement) {
    const style = getComputedStyle(box);
    const vertical = canScroll(style.overflowY, box.scrollHeight, box.clientHeight);
    const horizontal = canScroll(style.overflowX, box.scrollWidth, box.clientWidth);
    if (!vertical && !horizontal) continue;
    const outer = box.getBoundingClientRect();
    const inner = el.getBoundingClientRect();
    if (vertical) box.scrollTop += inner.top - outer.top - (box.clientHeight - inner.height) / 2;
    if (horizontal) box.scrollLeft += inner.left - outer.left - (box.clientWidth - inner.width) / 2;
    return;
  }
}

/** 주문을 고치고 돌아왔으면(?focus_order=주문 번호) 그 줄을 가운데에 놓고 잠깐 칠한다. */
function showReturnedRow(): void {
  const orderId = new URLSearchParams(window.location.search).get('focus_order') ?? '';
  if (!/^\d+$/.test(orderId)) return;
  const row = document.querySelector(`tr.measurement-row[data-order-id="${orderId}"]`)
    || document.querySelector(`tr[data-order-id="${orderId}"]`);
  if (!row) return;
  window.setTimeout(() => {
    if (!row.isConnected) return;
    row.scrollIntoView({ block: 'center' });
    row.classList.add('table-info');
    window.setTimeout(() => { row.classList.remove('table-info'); }, FOCUS_SHOWN_MS);
  }, FOCUS_WAIT_MS);
}

function toggleDetail(chevron: HTMLElement): void {
  const detail = document.getElementById(`detail-${chevron.dataset.orderId ?? ''}`);
  if (!detail) return;
  const open = chevron.getAttribute('aria-expanded') !== 'true';
  detail.hidden = !open;
  detail.setAttribute('aria-hidden', String(!open));
  chevron.setAttribute('aria-expanded', String(open));
  chevron.classList.toggle('is-open', open);
  if (!open) return;
  // 펼친 줄의 사진은 처음 펼칠 때 받는다.
  detail.querySelectorAll<HTMLImageElement>('img.lazy-detail-img[data-src]').forEach((image) => {
    image.src = image.dataset.src ?? '';
    image.removeAttribute('data-src');
  });
}

function startChevrons(): void {
  document.querySelectorAll<HTMLElement>('.measurement-chevron').forEach((chevron) => {
    chevron.addEventListener('click', (event) => {
      event.preventDefault();
      event.stopPropagation();
      toggleDetail(chevron);
    });
  });
}

/** `root` 의 data-today-date · data-selected-date · data-manager-filter 를 읽는다. */
export function startDashboard(root: HTMLElement, leaving: AbortSignal): void {
  const tbody = document.querySelector<HTMLElement>('.measurement-table tbody');
  if (!tbody) return;
  const { todayDate = '', selectedDate = '', managerFilter = '' } = root.dataset;
  const managers = noManagers();

  const sortRows = (edited?: HTMLElement): void => {
    if (!apply(tbody, managers.order)) return;
    recomputeManualAnchors();
    persistManualRows();
    if (edited) keepInView(edited);
  };
  const sortSoon = (edited?: HTMLElement): void => {
    window.setTimeout(() => { sortRows(edited); }, 0);
  };

  const today = document.querySelector<HTMLElement>(`[data-measurement-date-chip="${todayDate}"]`)
    || document.getElementById(`date-${todayDate}`);
  if (today) centerInScroller(today);
  // 손으로 넣은 줄은 아래에서 되살리므로 여기서는 주문 줄만 세운다.
  apply(tbody, managers.order);
  showReturnedRow();
  startChevrons();
  startUndated(managerFilter);
  startCellEdit(tbody, managers, sortSoon);
  startManualRows(tbody, selectedDate, sortRows);
  void loadManagers(managers, sortSoon);
  // 목록을 연 채 떠나면 적던 이름을 저장한다. 그냥 닫으면 말없이 사라진다.
  leaving.addEventListener('abort', dismissManagerPicker);
}
