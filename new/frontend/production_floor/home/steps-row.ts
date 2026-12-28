/** 공정 줄 고르기와 주소. 새로 고치거나 [다시 받기]를 눌러도 보던 주문이 그대로 골라져 있게 한다. */

import { shell } from '../../shell/bridges/shell';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { stepPanes, type StepPanes } from '../lib/sheet-links';
import { followAddress, replaceAddress } from './home-page';

export const rowOf = (id: string): Element | null => (id ? root.querySelector(`[data-foms-home-qrow="${id}"]`) : null);

export const rowHref = (row: Element | null): string => row?.querySelector('[data-foms-step-sheet]')?.getAttribute('href') ?? '';

/** 그 주문을 고른 내 공정 주소. 주문이 없으면 탭만 연다. */
export function orderHref(id = ''): string {
  const base = root.querySelector('[data-foms-step-base]')?.getAttribute('data-foms-step-base');
  const url = new URL(base || window.location.href, window.location.href);
  if (id) url.searchParams.set('order', id);
  return url.pathname + url.search;
}

export function keepAddress(href: string): void {
  if (!href) return;
  try {
    replaceAddress(href);
  } catch {
    // 주소를 못 바꿔도 화면은 그대로 쓴다.
  }
  followAddress(href);
}

/** 화면을 새로 받는다. 셸이 있으면 조각만 갈아 끼운다. */
export function openAddress(href: string): void {
  const url = new URL(href, window.location.href).href;
  const frame = shell();
  if (frame?.isShellFragmentSwapUrl?.(url)) void frame.navigateByShell(url, { bypassCache: true, replaceHistory: true });
  else window.location.replace(url);
}

let made: StepPanes | null = null;

/** 판을 받는 부품. 실리지 않았으면 null 이고, 그때는 줄의 링크가 그 주문 화면을 연다. */
export function panes(): StepPanes | null {
  made ??= stepPanes()?.create(rowHref) ?? null;
  return made;
}

/** 누르는 즉시 고른 줄을 바꾸고 판을 보인다. */
function selectRow(row: Element, queue: Element): void {
  for (const other of queue.querySelectorAll('[data-foms-home-qrow]')) {
    other.classList.toggle('is-on', other === row);
    if (other === row) other.setAttribute('aria-current', 'true');
    else other.removeAttribute('aria-current');
  }
  keepAddress(rowHref(row));
  panes()?.select(row);
}

/** 새 탭으로 열려는 누르기. */
const opensTab = (event: MouseEvent): boolean => event.metaKey || event.ctrlKey || event.shiftKey || event.button > 0;

/** 판이 보이면 판을 바꾸고, 태블릿을 세워 판이 보이지 않으면 작업 시트로 간다. */
export function pickRow(row: Element, event: MouseEvent): void {
  const target = event.target as Element;
  if (target.closest('[data-foms-home-step-done], [data-foms-step-cards]') || opensTab(event)) return;
  const link = target.closest('[data-foms-step-sheet]');
  const queue = row.closest('[data-foms-home-stepq]');
  if (!queue?.querySelector('[data-foms-step-panes]')?.getClientRects().length) {
    if (!link) return;
    event.preventDefault();
    window.location.assign(attr(link, 'data-foms-step-sheet'));
    return;
  }
  if (!panes()) return;
  if (link) event.preventDefault();
  selectRow(row, queue);
}

/** 공정 탭을 바꾸면 그 공정에서 고른 줄의 주소로 맞춘다. */
export function followTab(tab: Element): void {
  const queue = root.querySelector(`[data-foms-home-stepq="${attr(tab, 'data-foms-home-steptab')}"]`);
  const row = queue?.querySelector('[data-foms-home-qrow].is-on') ?? null;
  keepAddress(row ? rowHref(row) : orderHref());
  if (queue) panes()?.ensure(queue);
}

/** 판을 다시 받는다. 주문이 다른 공정으로 옮겨 갔으면 화면을 통째로 다시 받는다. */
export function retryPane(button: Element): void {
  const queue = button.closest('[data-foms-home-stepq]');
  const maker = panes();
  if (!queue || !maker) return;
  if (maker.isGone(queue)) openAddress(root.querySelector('[data-foms-home-reload]')?.getAttribute('href') || window.location.href);
  else maker.ensure(queue);
}
