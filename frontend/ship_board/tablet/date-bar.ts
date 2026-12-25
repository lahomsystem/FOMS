/** 태블릿 위 줄의 날짜 띠를 한 주씩 넘기고, 검색칸과 더보기 창을 여닫는다. */
import { oldScriptRan } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { hear } from '../lib/listen';

const WEEK = 7;
const TRACK = '[data-ship-days-track]';
const POP = '[data-ship-pop]';
const OPEN_POP = `${POP}.is-open`;
const TOGGLE = '[data-ship-more-toggle], [data-ship-search-toggle]';

/** 더보기 창에서 누르면 창도 함께 닫히는 단추. */
const CLOSES_POP = '[data-ship-cap-toggle], .js-shipment-export-trigger';

/** 시공 화면도 같은 날짜 띠를 옛 스크립트로 쓴다. 그 스크립트는 화면을 떠나도 남아 출고 화면의 띠까지 맡는다. */
const OLD_SCRIPT = '__FOMS_SHIP_DATEBAR_BOUND';

/** 날짜 단추 하나와 그 옆 틈의 너비. */
function dayWidth(track: Element): number {
  const day = track.querySelector('.foms-ship-day');
  if (!day) return 0;
  const gap = parseFloat(window.getComputedStyle(track).columnGap) || 0;
  return day.getBoundingClientRect().width + gap;
}

/** 더 넘길 날이 없는 쪽의 단추를 끈다. */
function syncArrows(track: Element): void {
  const bar = track.closest('.foms-ship-days');
  const before = bar?.querySelector<HTMLButtonElement>('[data-ship-days-nav="-1"]');
  const after = bar?.querySelector<HTMLButtonElement>('[data-ship-days-nav="1"]');
  if (before) before.disabled = track.scrollLeft <= 1;
  if (after) after.disabled = track.scrollLeft >= track.scrollWidth - track.clientWidth - 1;
}

/** 고른 날이 든 일곱 날 묶음을 보인다. */
function showSelected(track: Element): void {
  const days = [...track.querySelectorAll<HTMLElement>('.foms-ship-day')];
  const selected = Math.max(0, days.findIndex((day) => day.classList.contains('is-selected')));
  const first = days[Math.floor(selected / WEEK) * WEEK];
  track.scrollLeft = first && days[0] ? first.offsetLeft - days[0].offsetLeft : 0;
  syncArrows(track);
}

function turn(arrow: Element): void {
  const track = arrow.closest('.foms-ship-days')?.querySelector(TRACK);
  const direction = Number(arrow.getAttribute('data-ship-days-nav')) || 1;
  track?.scrollBy({ left: direction * dayWidth(track) * WEEK, behavior: 'smooth' });
}

/** 검색칸을 열면 바로 쓸 수 있게 커서를 둔다. */
function setPop(pop: Element, open: boolean): void {
  pop.classList.toggle('is-open', open);
  pop.querySelector(TOGGLE)?.setAttribute('aria-expanded', String(open));
  if (open) pop.querySelector<HTMLElement>('.foms-ship-pcbar__filter-q')?.focus();
}

function closePops(except?: Element): void {
  for (const pop of document.querySelectorAll(OPEN_POP)) if (pop !== except) setPop(pop, false);
}

function onClick({ target }: Event): void {
  if (!(target instanceof Element)) return;
  const arrow = target.closest('[data-ship-days-nav]');
  if (arrow) {
    turn(arrow);
    return;
  }
  const pop = target.closest(POP);
  if (!pop) {
    closePops();
  } else if (target.closest(TOGGLE)) {
    closePops(pop);
    setPop(pop, !pop.classList.contains('is-open'));
  } else if (target.closest(CLOSES_POP)) {
    setPop(pop, false);
  }
}

function onKey({ key }: KeyboardEvent): void {
  const pop = key === 'Escape' && document.querySelector(OPEN_POP);
  if (!pop) return;
  setPop(pop, false);
  pop.querySelector<HTMLElement>(TOGGLE)?.focus();
}

function onScroll({ target }: Event): void {
  if (target instanceof Element && target.matches(TRACK)) syncArrows(target);
}

export function startDateBar(root: HTMLElement): void {
  if (oldScriptRan(OLD_SCRIPT)) return;
  const showAll = (): void => root.querySelectorAll(TRACK).forEach(showSelected);
  const syncAll = (): void => root.querySelectorAll(TRACK).forEach(syncArrows);

  // 띠를 굴린 신호는 문서까지 올라오지 않아 잡는 차례(capture)에 듣는다.
  document.addEventListener('scroll', onScroll, true);
  window.addEventListener('resize', syncAll);
  // 시공 화면은 같은 띠에 옛 스크립트를 쓴다. 떠날 때 떼지 않으면 한 번 눌러 두 번 움직인다.
  stopWhenRemoved(root, [
    hear({
      click: onClick,
      keydown: onKey,
      'foms:erp-shell-fragment-swapped': showAll,
      'foms:main-content-swapped': showAll,
    }),
    () => document.removeEventListener('scroll', onScroll, true),
    () => window.removeEventListener('resize', syncAll),
  ]);
  showAll();
}
