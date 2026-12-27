/** 휴무 처리 창을 열고 닫고, 받은 신청으로 화면을 칠한다. */
import { setHtml } from '../../shell/html';
import { pageZoom } from '../../shell/zoom';
import { addLayer, showNotice } from '../layers';
import type { DayoffRequest, RequestBook } from './data';
import { PAGE, phoneList } from './phone-list';
import { rejectSheet } from './reject-sheet';
import { popTable, settingsCard } from './tables';

type LayerName = 'admin-list' | 'admin-reject';

const POP = '[data-fdo-pop]';
export const SETTINGS = '[data-fdo-admin-settings]';

const layerNamed = (name: LayerName): string => `[data-fdo-layer="${name}"]`;

export function closeLayer(name: LayerName): void {
  document.querySelectorAll(layerNamed(name)).forEach((layer) => layer.remove());
}

export function openList(): void {
  closeLayer('admin-list');
  addLayer('data-fdo-layer', 'admin-list', PAGE);
}

export function openReject(request: DayoffRequest): void {
  closeLayer('admin-reject');
  addLayer('data-fdo-layer', 'admin-reject', rejectSheet(request));
}

export function closePop(): void {
  document.querySelector(POP)?.remove();
}

/** 단추 바로 아래에 연다. 이미 열려 있으면 닫고 false 를 돌려준다. */
export function togglePop(button: HTMLElement): boolean {
  if (document.querySelector(POP)) {
    closePop();
    return false;
  }
  const pop = document.createElement('div');
  pop.className = 'fdo-pc fdo-pop';
  pop.setAttribute('data-fdo-pop', '');
  pop.setAttribute('role', 'dialog');
  pop.setAttribute('aria-label', '휴무 신청');
  pop.setAttribute('data-fdo-settings-url', button.getAttribute('data-fdo-settings-url') ?? '');
  pop.style.setProperty('top', `${Math.round((button.getBoundingClientRect().bottom + 8) / pageZoom())}px`);
  document.body.appendChild(pop);
  return true;
}

/** 맨 위에 있는 창 하나만 닫는다. */
export function closeTopWindow(): void {
  if (document.querySelector(layerNamed('admin-reject'))) closeLayer('admin-reject');
  else if (document.querySelector(layerNamed('admin-list'))) closeLayer('admin-list');
  else closePop();
}

export function showToast(message: string, shownFor?: number): void {
  showNotice('data-fdo-admin-toast', message, shownFor);
}

/** 신청을 받지 못했으면 여는 단추를 숨긴다. */
function paintButtons({ loaded, count }: RequestBook): void {
  document.querySelectorAll<HTMLElement>('[data-fdo-admin-count]').forEach((place) => {
    place.textContent = String(count);
    if (place.classList.contains('fdo-badge')) place.hidden = !count;
  });
  document.querySelectorAll<HTMLElement>('[data-fdo-admin-bar]').forEach((bar) => { bar.hidden = !loaded || !count; });
  document.querySelectorAll<HTMLElement>('[data-fdo-admin-open]').forEach((button) => { button.hidden = !loaded; });
}

export function paintWindows(book: RequestBook): void {
  paintButtons(book);
  const list = document.querySelector(`${layerNamed('admin-list')} [data-fdo-admin-main]`);
  if (list) setHtml(list, phoneList(book));
  const pop = document.querySelector(POP);
  if (pop) setHtml(pop, popTable(book, pop.getAttribute('data-fdo-settings-url') ?? ''));
  const settings = document.querySelector<HTMLElement>(SETTINGS);
  if (!settings || !book.loaded) return;
  setHtml(settings, settingsCard(book));
  settings.hidden = false;
}
