/** PC 화면: 완료 목록 · 자세히 · AS 목록 세 칸. 칸마다 안쪽에서 따로 넘겨 본다. */
import { doneCountLabel, visitDeskRow, visitDetail } from './as-visit';
import { constructionChips } from './cards';
import { orderDetail } from './desk-detail';
import { dayWithWeekday } from '../shell/dates';
import { dayGroupsHtml, dayNavHtml } from './lib/day-nav';
import {
  asOrders, desk, doneRows, filterAs, keepSelection, kindFromStatus, kindInAsBox, PAGE, searchWord, selectedRow, type AsFilter,
} from './lib/desk-choice';
import { html, setHtml, type Html } from '../shell/html';
import { doneOrders, findOrder, finishedCount, isVisitId } from './lib/lists';
import {
  allPhotoCount, asWorker, crewName, doneDay, firstPhotoKind, firstWorker, isAsDone, isAsOpen, salesManagerText,
} from './lib/orders';
import { AS_OPEN_CHIP, asDoneChip, emptyNote, photoCountChip } from './lib/parts';
import { state } from './lib/state';
import { joinDots } from './lib/text';
import type { Order, PhotoKind, Row } from './lib/types';
import { remakeChip, remakeWhen } from './remake';

/** 화면이 낮아도 칸이 이보다 낮아지지는 않는다. */
const MIN_HEIGHT = 520;
const BOTTOM_GAP = 12;

function queueRow(order: Order, kind: PhotoKind, isAs: boolean, sub: string, chips: Html | Html[]): Html {
  const isActive = order.id === desk.selected && (desk.kind || kindFromStatus(order)) === kind;
  return html`<button type="button" class="foms-cmp-qrow${isAs ? ' is-as' : ''}${isActive ? ' is-active' : ''}"
    data-cmp-pick="${order.id}" data-cmp-kind="${kind}" data-order-id="${order.id}">
    <span class="foms-cmp-qrow__main">
      <span class="foms-cmp-qrow__title"><strong>${order.customer_name}</strong> <span>#${order.id}</span></span>
      <span class="foms-cmp-qrow__sub">${sub}</span>
    </span>
    ${chips}
  </button>`;
}

function workerAndSales(order: Order): string {
  return joinDots([crewName(order) || '기사 미정', salesManagerText(order)]);
}

function doneQueueRow(row: Row): Html {
  if (row.isVisit) return visitDeskRow(row, desk.selected);
  return queueRow(row, 'construction', false, workerAndSales(row), constructionChips(row));
}

function asSub(order: Order): string {
  if (order.remake) return `${remakeWhen(order)} · ${firstWorker(order) || '기사 미정'}`;
  const worker = asWorker(order) || '기사 미정';
  if (isAsOpen(order)) {
    return `${order.as_visit_date ? `${dayWithWeekday(order.as_visit_date)} 방문` : '방문 날짜 미정'} · ${worker}`;
  }
  return isAsDone(order) ? `${dayWithWeekday(doneDay(order))} 끝 · ${worker}` : workerAndSales(order);
}

function asChip(order: Order): Html {
  if (order.remake) return remakeChip(order);
  if (isAsOpen(order)) return AS_OPEN_CHIP;
  return isAsDone(order) ? asDoneChip(allPhotoCount(order)) : photoCountChip(order.photo_count);
}

function asQueueRow(order: Order): Html {
  return queueRow(order, kindInAsBox(order), order.status.startsWith('AS_'), asSub(order), asChip(order));
}

function doneBox(rows: readonly Row[]): Html {
  const isWeek = desk.day === 'all';
  const none = isWeek ? '이번 주에 완료된 시공이 없습니다' : '이날 완료된 시공이 없습니다';
  return html`
    <div class="foms-cmp-qhead"><h2>완료</h2><span>${doneCountLabel(rows, isWeek && !searchWord())}</span></div>
    <div class="foms-cmp-scroll">
      ${rows.length ? dayGroupsHtml(rows, state.today, doneQueueRow, 'foms-cmp-qgroup') : emptyNote(none)}
    </div>`;
}

function filterChip(filter: AsFilter, label: string, orders: readonly Order[]): Html {
  return html`<button type="button" class="foms-cmp-aschip" data-cmp-asfilter="${filter}"
    aria-pressed="${String(filter === desk.asFilter)}">${label} ${filterAs(orders, filter).length}</button>`;
}

function noAsText(): string {
  if (desk.asFilter === 'remake') return '진행 중인 재시공이 없습니다';
  return desk.day === 'all' ? '이번 주 AS 가 없습니다' : '이날 AS 가 없습니다';
}

function asBox(orders: readonly Order[], shown: readonly Order[]): Html {
  const openCount = orders.filter(isAsOpen).length;
  const isRemake = desk.asFilter === 'remake';
  const count = isRemake ? `진행 ${shown.length}` : `접수 ${openCount} · 끝 ${orders.length - openCount}`;
  const left = shown.length - desk.asShown;
  return html`
    <div class="foms-cmp-qhead is-as-head">
      <div class="foms-cmp-qhead__line"><h2>${isRemake ? '재시공' : 'AS'}</h2><span>${count}</span></div>
      <div class="foms-cmp-aschips">
        ${[filterChip('all', '전체', orders), filterChip('set', '방문 잡힘', orders), filterChip('remake', '재시공', orders)]}
      </div>
    </div>
    <div class="foms-cmp-scroll">
      ${shown.length ? shown.slice(0, desk.asShown).map(asQueueRow) : emptyNote(noAsText())}
      <div class="foms-cmp-more-wrap">
        <button type="button" class="foms-cmp-more-btn" data-cmp-asmore${left > 0 ? '' : ' disabled'}>${left > 0 ? `${left}건 더 보기` : '다 봤습니다'}</button>
      </div>
    </div>`;
}

/** 다른 집을 골랐을 때만 맨 위로 올린다. */
function drawDetail(box: Element): void {
  const row = selectedRow();
  const kind = row && !row.isVisit ? desk.kind || kindFromStatus(row) : null;
  const shown = row ? `${row.id}:${kind || ''}` : '';
  box.classList.toggle('is-as', kind === 'as' || Boolean(row?.isVisit && row.verdict === 'unresolved'));
  if (!row || box.getAttribute('data-shown') !== shown) box.scrollTop = 0;
  box.setAttribute('data-shown', shown);
  if (!row) setHtml(box, emptyNote('목록에서 하나를 골라 주세요'));
  else setHtml(box, row.isVisit ? visitDetail(row) : orderDetail(row, kind || 'construction'));
}

function redrawKeepingScroll(box: Element, content: Html): void {
  const top = box.querySelector('.foms-cmp-scroll')?.scrollTop || 0;
  setHtml(box, content);
  const scroll = box.querySelector('.foms-cmp-scroll');
  if (scroll) scroll.scrollTop = top;
}

function drawHead(root: HTMLElement): void {
  const count = root.querySelector('[data-cmp-today-count]');
  const doneToday = doneOrders().filter((order) => doneDay(order) === state.today);
  if (count) count.textContent = `오늘 끝남 ${doneToday.length}건`;
  const days = root.querySelector('[data-cmp-desk-days]');
  if (!days) return;
  setHtml(days, dayNavHtml({
    today: state.today, selected: desk.day, countOn: finishedCount, attr: 'data-cmp-desk-day', wide: true,
  }));
}

export function renderDesk(root: HTMLElement): void {
  const queue = root.querySelector('[data-cmp-queue]');
  const detail = root.querySelector('[data-cmp-detail]');
  const asList = root.querySelector('[data-cmp-asbox]');
  if (!queue || !detail || !asList) return;
  drawHead(root);
  const rows = doneRows();
  const orders = asOrders();
  const shownAs = filterAs(orders, desk.asFilter);
  keepSelection(rows, shownAs);
  redrawKeepingScroll(queue, doneBox(rows));
  redrawKeepingScroll(asList, asBox(orders, shownAs));
  drawDetail(detail);
  fitDesk(root);
}

/** 세 칸을 화면 아래까지 맞춘다. 앱의 확대는 html 의 zoom 이라 잰 값을 나눈다. */
export function fitDesk(root: HTMLElement): void {
  const box = root.querySelector<HTMLElement>('.foms-cmp-desk');
  if (!box?.offsetParent) return;
  const zoom = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--foms-ui-zoom')) || 1;
  const height = Math.floor((window.innerHeight - box.getBoundingClientRect().top - BOTTOM_GAP) / zoom);
  box.style.setProperty('--cmp-desk-h', `${Math.max(MIN_HEIGHT, height)}px`);
}

/** 알림에서 온 집을 골라 보이게 한다. */
export function focusOrder(root: HTMLElement, orderId: string): void {
  const order = findOrder(orderId);
  if (!order) return;
  const isBuildDone = order.status === 'COMPLETED' || order.status === 'CS';
  if (isBuildDone && !order.this_week && desk.day === 'all') desk.day = doneDay(order) || 'all';
  if (desk.selected !== order.id || desk.pinned !== order.id) {
    desk.selected = order.id;
    desk.pinned = order.id;
    desk.kind = firstPhotoKind(order);
    renderDesk(root);
  }
  const card = root.querySelector<HTMLElement>(`#erp-completion-list [data-order-id="${order.id}"]`);
  if (card?.offsetParent) card.scrollIntoView({ block: 'center' });
}

function openCalendar(input: HTMLInputElement): void {
  try {
    input.showPicker();
  } catch {
    input.focus(); // 막힌 브라우저에서는 칸을 눌러 직접 고른다.
  }
}

/** 누른 단추에 맞게 상태를 바꾼다. 세 칸과 상관없는 곳이면 false. */
function applyClick(target: Element): boolean {
  const day = target.closest('[data-cmp-desk-day]');
  const filter = target.closest('[data-cmp-asfilter]');
  const pick = target.closest('[data-cmp-pick]');
  if (day) {
    desk.day = day.getAttribute('data-cmp-desk-day') || '';
    desk.selected = null;
    desk.kind = null;
  } else if (filter) {
    desk.asFilter = filter.getAttribute('data-cmp-asfilter') as AsFilter;
    desk.asShown = PAGE;
  } else if (target.closest('[data-cmp-asmore]')) {
    desk.asShown += PAGE;
  } else if (pick) {
    const id = pick.getAttribute('data-cmp-pick') || '';
    desk.selected = isVisitId(id) ? id : Number(id);
    desk.kind = pick.getAttribute('data-cmp-kind') as PhotoKind | null;
  } else {
    return false;
  }
  return true;
}

export type PickDay = (iso: string, apply: (iso: string) => void) => void;

export function bindDesk(root: HTMLElement, pickDay: PickDay): void {
  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const calendar = target.closest<HTMLInputElement>('.foms-cmp-day.is-cal input');
    if (calendar && 'showPicker' in calendar) openCalendar(calendar);
    else if (applyClick(target)) renderDesk(root);
  });
  root.addEventListener('change', (event) => {
    const input = (event.target as Element).closest<HTMLInputElement>('[data-cmp-desk-day-pick]');
    if (!input) return;
    pickDay(input.value, (iso) => {
      desk.day = iso;
      desk.selected = null;
    });
  });
  root.addEventListener('input', (event) => {
    const input = (event.target as Element).closest<HTMLInputElement>('[data-cmp-search]');
    if (!input) return;
    desk.query = input.value || '';
    desk.pinned = null;
    desk.asShown = PAGE;
    renderDesk(root);
  });
}
